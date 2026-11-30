"""传感器平台。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_CUST_NO, DOMAIN, NAME
from .coordinator import HuayanWaterCoordinator

CURRENCY = "元"


@dataclass(frozen=True, kw_only=True)
class HuayanSensorDescription(SensorEntityDescription):
    """带取值函数的描述。"""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _days_since(data: dict[str, Any]) -> int | None:
    read_date: date | None = data.get("read_date")
    if not read_date:
        return None
    return (dt_util.now().date() - read_date.date()).days


SENSORS: tuple[HuayanSensorDescription, ...] = (
    HuayanSensorDescription(
        key="current_usage",
        name="当期用水量",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:water",
        value_fn=lambda d: d["cur_usage"],
        attrs_fn=lambda d: {
            "年度累计": d["year_total"],
            "当期金额": d["cur_amount"],
            "阶梯": d["tier"],
            "单价": d["tier_price"],
            "欠费": d["outstanding"],
        },
    ),
    HuayanSensorDescription(
        key="year_total",
        name="年度累计用水量",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        icon="mdi:water-pump",
        value_fn=lambda d: d["year_total"],
    ),
    HuayanSensorDescription(
        key="current_amount",
        name="当期金额",
        native_unit_of_measurement=CURRENCY,
        icon="mdi:cash",
        value_fn=lambda d: d["cur_amount"],
    ),
    HuayanSensorDescription(
        key="outstanding",
        name="欠费",
        native_unit_of_measurement=CURRENCY,
        icon="mdi:alert-circle-outline",
        value_fn=lambda d: d["outstanding"],
    ),
    HuayanSensorDescription(
        key="tier",
        name="当前阶梯",
        icon="mdi:stairs",
        value_fn=lambda d: d["tier"],
    ),
    HuayanSensorDescription(
        key="tier_price",
        name="当前阶梯单价",
        native_unit_of_measurement="元/m³",
        icon="mdi:cash-multiple",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d["tier_price"],
    ),
    HuayanSensorDescription(
        key="last_reading_usage",
        name="最近抄表水量",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:gauge",
        value_fn=lambda d: d["last_usage"],
        attrs_fn=lambda d: {
            "抄表日期": d["read_date_raw"],
            "抄码": d["meter"],
            "本期应收": d["last_bill_yuan"],
        },
    ),
    HuayanSensorDescription(
        key="meter_reading",
        name="水表抄码",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:counter",
        value_fn=lambda d: d["meter"],
    ),
    HuayanSensorDescription(
        key="last_reading_date",
        name="最近抄表日期",
        device_class=SensorDeviceClass.DATE,
        icon="mdi:calendar-check",
        value_fn=lambda d: d["read_date"].date() if d["read_date"] else None,
    ),
    HuayanSensorDescription(
        key="days_since_reading",
        name="距上次抄表",
        native_unit_of_measurement="天",
        icon="mdi:calendar-clock",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_days_since,
    ),
    HuayanSensorDescription(
        key="neighbor_avg",
        name="芜湖居民平均用量",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        icon="mdi:account-group",
        entity_registry_enabled_default=False,
        value_fn=lambda d: d["neighbor_avg"],
    ),
    HuayanSensorDescription(
        key="bill_amount",
        name="最新账期金额",
        native_unit_of_measurement=CURRENCY,
        icon="mdi:receipt-text",
        value_fn=lambda d: d["bill_amount"],
        attrs_fn=lambda d: {
            "账期": d["bill_period"],
            "该期用水量": d["bill_usage"],
            "缴费日期": d["bill_paid_date"],
            "缴费方式": d["bill_pay_method"],
            "实收金额": d["bill_paid_amount"],
        },
    ),
    HuayanSensorDescription(
        key="bill_period",
        name="最新账期",
        icon="mdi:calendar-month",
        value_fn=lambda d: d["bill_period"],
    ),
    HuayanSensorDescription(
        key="pay_method",
        name="最新缴费方式",
        icon="mdi:credit-card-outline",
        entity_registry_enabled_default=False,
        value_fn=lambda d: d["bill_pay_method"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """根据配置项创建传感器。"""
    coordinator: HuayanWaterCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HuayanSensor(coordinator, entry, description) for description in SENSORS
    )


class HuayanSensor(CoordinatorEntity[HuayanWaterCoordinator], SensorEntity):
    """芜湖华衍水务传感器。"""

    entity_description: HuayanSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HuayanWaterCoordinator,
        entry: ConfigEntry,
        description: HuayanSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._cust_no = entry.data[CONF_CUST_NO]
        self._attr_unique_id = f"{self._cust_no}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._cust_no)},
            name=f"{NAME} {self._cust_no}",
            manufacturer="芜湖华衍水务",
            model="微信营业厅",
            configuration_url="https://whwechat.ahhuayanwater.com/",
        )

    @property
    def native_value(self) -> Any:
        """当前值。"""
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """附加属性。"""
        if not self.coordinator.data or not self.entity_description.attrs_fn:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
