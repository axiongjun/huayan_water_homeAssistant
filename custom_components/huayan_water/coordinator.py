"""数据抓取与协调器。"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    API_APP_ID,
    API_BASE,
    API_PATHS,
    API_REFERER,
    CONF_CUST_NO,
    DEFAULT_SCAN_INTERVAL,
    NAME,
    UA,
)

_LOGGER = logging.getLogger(__name__)

HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Origin": API_BASE,
    "Referer": API_REFERER,
    "User-Agent": UA,
}


class HuayanApiError(Exception):
    """接口返回异常。"""


async def _post(
    session: aiohttp.ClientSession,
    path: str,
    *,
    params: dict[str, str] | None = None,
    data: dict[str, str] | None = None,
) -> dict[str, Any]:
    """POST 请求并返回 JSON。"""
    try:
        async with session.post(
            API_BASE + path,
            params=params,
            data=data,
            headers=HEADERS,
            timeout=aiohttp.ClientTimeout(total=25),
        ) as resp:
            resp.raise_for_status()
            payload = await resp.json(content_type=None)
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise HuayanApiError(f"请求 {path} 失败: {err}") from err
    except ValueError as err:
        raise HuayanApiError(f"{path} 返回非 JSON: {err}") from err

    if not isinstance(payload, dict) or payload.get("code") != "0000":
        raise HuayanApiError(f"{path} 返回异常: {str(payload)[:120]}")
    return payload


async def _fetch_summary(session: aiohttp.ClientSession, cust_no: str) -> dict[str, Any]:
    return await _post(
        session,
        API_PATHS["summary"],
        params={"appId": API_APP_ID},
        data={"curCustNo": cust_no, "enterPriseFlag": ""},
    )


async def _fetch_usage(
    session: aiohttp.ClientSession, cust_no: str, year: int
) -> list[dict[str, Any]]:
    payload = await _post(
        session,
        API_PATHS["usage"],
        params={
            "appid": API_APP_ID,
            "openId": "homeassistant",
            "custNo": cust_no,
            "year": str(year),
            "enterPriseFlag": "",
        },
    )
    return payload.get("list") or []


async def _fetch_bill(
    session: aiohttp.ClientSession, cust_no: str
) -> list[dict[str, Any]]:
    payload = await _post(
        session,
        API_PATHS["bill"],
        params={"appId": API_APP_ID, "openId": "homeassistant", "enterPriseFlag": ""},
        data={"curCustNo": cust_no, "year": "", "enterPriseFlag": ""},
    )
    return payload.get("list") or []


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_read_date(value: str | None) -> datetime | None:
    if not value or len(value) < 8:
        return None
    try:
        return datetime.strptime(value[0:8], "%Y%m%d")
    except ValueError:
        return None


def _pick_latest(records: list[dict[str, Any]]) -> dict[str, Any]:
    """按抄表日期取最新一条。

    不依赖上游返回顺序：日期为 14 位数字串，字典序与时间序一致。
    """
    if not records:
        return {}
    return max(records, key=lambda item: str(item.get("readDate") or ""))


def _bill_amount_for(
    bills: list[dict[str, Any]], reading: dict[str, Any]
) -> float:
    """取某次抄表对应的应收金额（元）。

    按抄表日期与账单精确匹配，匹配不到才回退到最新账单。金额统一
    从账单记录取，避免与用水记录的金额字段混用（两者语义不同）。
    """
    read_date = str(reading.get("readDate") or "")
    if read_date:
        for bill in bills:
            if str(bill.get("readDate") or "") == read_date:
                return _to_float(bill.get("rcvblAmt")) / 100
    return _to_float(_pick_latest(bills).get("rcvblAmt")) / 100



class HuayanWaterCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """轮询三个接口并整合成一份数据。"""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.cust_no: str = entry.data[CONF_CUST_NO]
        super().__init__(
            hass,
            _LOGGER,
            name=f"{NAME} {self.cust_no}",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        session = async_get_clientsession(self.hass)
        try:
            summary = await _fetch_summary(session, self.cust_no)
            year = dt_util.now().year
            readings = await _fetch_usage(session, self.cust_no, year)
            if not readings:
                # 年初还没抄表时回退到去年
                readings = await _fetch_usage(session, self.cust_no, year - 1)
            bills = await _fetch_bill(session, self.cust_no)
        except HuayanApiError as err:
            raise UpdateFailed(str(err)) from err

        if not readings:
            _LOGGER.warning(
                "%s 当年与去年均未返回抄表记录，抄表类传感器将无数据", self.cust_no
            )
        if not bills:
            _LOGGER.warning(
                "%s 未返回账单记录，账期类传感器将无数据", self.cust_no
            )

        latest = _pick_latest(readings)
        last_bill = _pick_latest(bills)

        read_dt = _parse_read_date(latest.get("readDate"))
        data: dict[str, Any] = {
            "cust_no": self.cust_no,
            # 当期
            "cur_usage": _to_float(summary.get("curWaterUsg")),
            "year_total": _to_float(summary.get("totalWaterUsg")),
            "cur_amount": _to_float(summary.get("curAmount")),
            "outstanding": _to_float(summary.get("totalRcvblAmt")),
            "tier": summary.get("curWaterStp") or "未知",
            "tier_price": _to_float(summary.get("curWaterStpDJ")),
            "tier_rank": summary.get("curWaterStpRK"),
            # 最近抄表
            "last_usage": _to_float(latest.get("waterUsg")),
            "meter": _to_float(latest.get("readMeter")),
            "read_date": read_dt,
            "read_date_raw": latest.get("readDate"),
            "neighbor_avg": _to_float(latest.get("waterAvg")),
            "last_bill_yuan": _bill_amount_for(bills, latest),
            # 最新账期
            "bill_amount": _to_float(last_bill.get("rcvblAmt")) / 100,
            "bill_period": last_bill.get("rcvblYm"),
            "bill_usage": _to_float(last_bill.get("waterUsg")),
            "bill_paid_date": last_bill.get("rcvedDate"),
            "bill_pay_method": last_bill.get("rcvedWay"),
            "bill_paid_amount": _to_float(last_bill.get("rcvedAmt")),
        }
        _LOGGER.debug("%s 数据更新: %s", self.cust_no, data)
        return data
