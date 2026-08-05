"""
天气查询 MCP 服务器
使用高德地图天气 API（国内可访问）
"""
import os
import asyncio
import httpx
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from collections import defaultdict
from datetime import datetime

load_dotenv()

mcp = FastMCP("WeatherServer")

# 高德地图 API 配置（国内可用，免费）
AMAP_KEY = os.getenv("AMAP_API_KEY", "")
AMAP_WEATHER_URL = "https://restapi.amap.com/v3/weather/weatherInfo"

# 中文城市名 -> 城市adcode（高德使用）
CITY_ADCODE = {
    "北京": "110000", "上海": "310000", "广州": "440100", "深圳": "440300",
    "杭州": "330100", "南京": "320100", "武汉": "420100", "成都": "510100",
    "重庆": "500000", "西安": "610100", "厦门": "350200", "青岛": "370200",
    "大连": "210200", "天津": "120000", "苏州": "320500", "长沙": "430100",
    "哈尔滨": "230100", "长春": "220100", "沈阳": "210100", "济南": "370100",
    "福州": "350100", "昆明": "530100", "贵阳": "520100", "南宁": "450100",
    "海口": "460100", "拉萨": "540100", "银川": "640100", "西宁": "630100",
    "兰州": "620100", "呼和浩特": "150100", "乌鲁木齐": "650100",
    "台北": "710000", "香港": "810000", "澳门": "820000",
    "东京": "JP", "首尔": "KR", "伦敦": "UK", "巴黎": "FR",
    "纽约": "US", "新加坡": "SG", "曼谷": "TH", "悉尼": "AU",
}


def get_city_code(city: str) -> str:
    """获取城市代码：中文名查adcode，英文名直接返回"""
    city = city.strip()
    if city in CITY_ADCODE:
        return CITY_ADCODE[city]
    # 英文城市名直接返回
    return city


async def fetch_amap_weather(city: str, extensions: str = "base") -> dict:
    """调用高德地图天气 API"""
    if not AMAP_KEY:
        return {"error": "AMAP_API_KEY 未配置，请在 .env 中设置 AMAP_API_KEY"}
    city_code = get_city_code(city)
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        params = {
            "key": AMAP_KEY,
            "city": city_code,
            "extensions": extensions,
            "output": "JSON"
        }
        response = await client.get(AMAP_WEATHER_URL, params=params)
        data = response.json()
        if data.get("status") != "1":
            return {"error": f"API error: {data.get('info', 'unknown')}"}
        return data


def format_current(data: dict) -> str:
    """格式化当前天气"""
    lives = data.get("lives", [])
    if not lives:
        return "[ERROR] No weather data"
    w = lives[0]
    return (
        f"[Weather] {w.get('city', 'Unknown')}\n"
        f"  Condition: {w.get('weather', 'unknown')}\n"
        f"  Temperature: {w.get('temperature', 'N/A')}C\n"
        f"  Wind: {w.get('winddirection', 'N/A')} {w.get('windpower', 'N/A')}\n"
        f"  Humidity: {w.get('humidity', 'N/A')}%"
    )


def format_forecast(data: dict) -> str:
    """格式化天气预报"""
    forecasts = data.get("forecasts", [])
    if not forecasts:
        return "[ERROR] No forecast data"
    f = forecasts[0]
    city = f.get("city", "Unknown")
    casts = f.get("casts", [])

    result = [f"[Forecast] {city}"]
    result.append("-" * 30)

    will_rain = False
    rain_days = []

    for day in casts:
        date = day.get("date", "").replace(f"{datetime.now().year}-", "")  # 简化日期
        day_weather = day.get("dayweather", "")
        night_weather = day.get("nightweather", "")
        day_temp = day.get("daytemp", "?")
        night_temp = day.get("nighttemp", "?")
        day_wind = day.get("daywind", "")

        is_rain = any(w in (day_weather + night_weather) for w in ["雨", "雪", "雷"])
        rain_mark = "[RAIN]" if is_rain else "[FINE]"
        if is_rain:
            will_rain = True
            rain_days.append(date)

        result.append(f"{rain_mark} {date}: {day_weather}/{night_weather}")
        result.append(f"      {day_temp}/{night_temp}C Wind: {day_wind}")

    result.append("-" * 30)
    if will_rain:
        result.append(f"[TIP] Rain on: {', '.join(rain_days)}. Bring an umbrella!")
    else:
        result.append("[TIP] No significant rain expected.")

    return "\n".join(result)


@mcp.tool()
async def query_weather(city: str) -> str:
    """
    [Current weather] Get the current real-time weather for a city.
    Use this for questions about TODAY's or CURRENT weather.
    For future forecasts, use query_weather_forecast instead.

    Args:
        city: City name in Chinese (e.g. 北京, 哈尔滨, 东京) or English

    Returns:
        Current weather info with temperature, weather condition, humidity
    """
    try:
        data = await fetch_amap_weather(city, "base")
        if "error" in data:
            return f"[ERROR] {data['error']}"
        return format_current(data)
    except Exception as e:
        return f"[ERROR] Weather query failed: {type(e).__name__}"


@mcp.tool()
async def query_weather_forecast(city: str, days: int = 3) -> str:
    """
    [Weather forecast] Get the weather forecast for the next few days.
    Use this for questions about "future weather", "will it rain", "next few days".
    For current weather, use query_weather instead.

    Args:
        city: City name in Chinese (e.g. 北京, 哈尔滨) or English
        days: Number of days (1-4, default 3)

    Returns:
        Forecast info with daily conditions and temperature
    """
    days = max(1, min(4, days))
    try:
        data = await fetch_amap_weather(city, "all")
        if "error" in data:
            return f"[ERROR] {data['error']}"
        return format_forecast(data)
    except Exception as e:
        return f"[ERROR] Forecast query failed: {type(e).__name__}"


@mcp.tool()
async def get_weather_tips(season: str) -> str:
    """
    Get seasonal weather tips.

    Args:
        season: Season name (spring, summer, autumn, winter)

    Returns:
        Seasonal weather tips
    """
    tips = {
        "spring": "[TIPS] Spring: Windy, keep warm, watch for pollen.",
        "summer": "[TIPS] Summer: Stay hydrated, avoid peak sun, use sunscreen.",
        "autumn": "[TIPS] Autumn: Variable temps, dress in layers.",
        "winter": "[TIPS] Winter: Keep warm, careful in snow/ice.",
    }
    return tips.get(season.lower(), f"[ERROR] Unknown season: {season}. Use spring/summer/autumn/winter.")


if __name__ == "__main__":
    mcp.run(transport='stdio')
