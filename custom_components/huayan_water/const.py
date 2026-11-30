"""常量定义。"""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "huayan_water"
NAME = "芜湖华衍水务"
VERSION = "1.0.2"

CONF_CUST_NO = "cust_no"

# ---------------------------------------------------------------------------
# 上游接口配置
#
# 本集成读取上游微信营业厅页面的接口，该接口为非公开接口，无稳定性承诺，
# 上游改版即失效。域名、路径、公共参数统一收敛在本段，变更时只需改这里。
# ---------------------------------------------------------------------------
API_BASE = "https://whwechat.ahhuayanwater.com"
API_APP_ID = "wx40d2415a662c8ac3"

API_PATHS = {
    "summary": "/weixin/water/getWaterInfo",
    "usage": "/weixin/water/waterUsg",
    "bill": "/weixin/weixinOwnWater/getBillInfo",
}

API_REFERER = f"{API_BASE}/weixin/weixinOwnWater?appId={API_APP_ID}"

# 移动端浏览器标识，与上游页面自身的访问环境保持一致
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36 "
    "NetType/WIFI MicroMessenger/7.0.20.1781(0x6700143B) "
    "WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf254200d) XWEB/26134 Flue"
)

# 抄表周期约 3 个月，6 小时刷新一次足以覆盖数据变化
DEFAULT_SCAN_INTERVAL = timedelta(hours=6)
