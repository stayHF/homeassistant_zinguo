# _*_ coding: utf-8 _*_
"""Zinguo cloud API client.

注意：本模块保持同步实现（基于 requests）。所有网络调用应由调用方
（__init__.py 中的 ZinguoUpdateManager）通过 hass.async_add_executor_job
放入执行器运行，避免阻塞 Home Assistant 的事件循环。
"""

import hashlib
import logging
import time

import requests

from .const import (
    CONF_WARMING_SWITCH_1,
    CONF_WARMING_SWITCH_2,
    CONF_WIND_SWITCH,
    CONF_LIGHT_SWITCH,
    CONF_VENTILATION_SWITCH,
    CONF_TEMPERATURE,
    CONF_ON,
    CONF_OFF,
    BASE_URL,
    BASE_HEADERS,
)

_LOGGER = logging.getLogger(__name__)

# 统一超时时间，避免请求长期挂起
REQUEST_TIMEOUT = 5


class ZinguoSwitchB2:
    """Client for the Zinguo cloud API."""

    def __init__(self, master_user: str, password: str) -> None:
        self.master_user = master_user
        self.password = password
        self.mac: str | None = None
        self.token: str | None = None

        # 状态变化标记
        self.warmingSwitch1StateChange = False
        self.warmingSwitch2StateChange = False
        self.windSwitchStateChange = False
        self.lightSwitchStateChange = False
        self.ventilationSwitchStateChange = False

        # 旧状态 (用于对比)
        self.warmingSwitch1StateOld = CONF_OFF
        self.warmingSwitch2StateOld = CONF_OFF
        self.windSwitchStateOld = CONF_OFF
        self.lightSwitchStateOld = CONF_OFF
        self.ventilationSwitchStateOld = CONF_OFF

        # 新状态 (当前云端最新状态)
        self.warmingSwitch1StateNew = CONF_OFF
        self.warmingSwitch2StateNew = CONF_OFF
        self.windSwitchStateNew = CONF_OFF
        self.lightSwitchStateNew = CONF_OFF
        self.ventilationSwitchStateNew = CONF_OFF

        self.temperatureState = "0"
        
    def build_headers(self) -> dict:
        """登录前不传 token，登录后传入 token。每次返回新字典，避免共享状态。"""
        headers = BASE_HEADERS.copy()
        if self.token:
        	headers["x-access-token"] = self.token
        return headers

    # ------------------------------------------------------------------
    # 认证
    # ------------------------------------------------------------------
    def login(self) -> bool:
        """登录并获取 token 与设备 mac。"""
        url = f"{BASE_URL}/customer/login"
        hash_pass = hashlib.sha1(self.password.encode("utf-8")).hexdigest()
        data = {"account": self.master_user, "password": hash_pass}

        try:
            resp = requests.post(
                url, json=data, headers=self.build_headers(), timeout=REQUEST_TIMEOUT
            )
            resp.raise_for_status()
            json_data = resp.json()
            self.token = json_data["token"]
            self.mac = json_data["deviceIds"][0]["mac"]
            _LOGGER.debug("ZINGUO: login success, mac=%s", self.mac)
            return True
        except Exception as err:
            _LOGGER.warning("ZINGUO: login failed: %s", err)
            return False

    def _ensure_login(self) -> bool:
        """确保已登录。"""
        if self.token and self.mac:
            return True
        return self.login()

    # ------------------------------------------------------------------
    # 状态查询
    # ------------------------------------------------------------------
    def get_status(self) -> bool:
        """获取设备最新状态。"""
        _LOGGER.debug("ZINGUO: get_status")
        if not self._ensure_login():
            return False

        url = f"{BASE_URL}/device/getDeviceByMac?mac={self.mac}"
        try:
            resp = requests.get(url, headers=self.build_headers(), timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            json_data = resp.json()
        except Exception as err:
            _LOGGER.warning("ZINGUO: get_status request failed: %s", err)
            self.token = None  # token 可能失效，清理
            return False

        try:
            # 保存旧值
            self.warmingSwitch1StateOld = self.warmingSwitch1StateNew
            self.warmingSwitch2StateOld = self.warmingSwitch2StateNew
            self.windSwitchStateOld = self.windSwitchStateNew
            self.lightSwitchStateOld = self.lightSwitchStateNew
            self.ventilationSwitchStateOld = self.ventilationSwitchStateNew

            # 读取新值
            self.warmingSwitch1StateNew = json_data[CONF_WARMING_SWITCH_1]
            self.warmingSwitch2StateNew = json_data[CONF_WARMING_SWITCH_2]
            self.windSwitchStateNew = json_data[CONF_WIND_SWITCH]
            self.lightSwitchStateNew = json_data[CONF_LIGHT_SWITCH]
            self.ventilationSwitchStateNew = json_data[CONF_VENTILATION_SWITCH]
            self.temperatureState = json_data[CONF_TEMPERATURE]
            return True
        except Exception as err:
            _LOGGER.warning(
                "ZINGUO: get_status parse failed: %s, data=%s", err, json_data
            )
            return False

    def get_state_change(self) -> None:
        """对比新旧状态，标记发生变化的开关。"""
        self.warmingSwitch1StateChange = (self.warmingSwitch1StateOld != self.warmingSwitch1StateNew)
        self.warmingSwitch2StateChange = (self.warmingSwitch2StateOld != self.warmingSwitch2StateNew)
        self.windSwitchStateChange = (self.windSwitchStateOld != self.windSwitchStateNew)
        self.lightSwitchStateChange = (self.lightSwitchStateOld != self.lightSwitchStateNew)
        self.ventilationSwitchStateChange = (self.ventilationSwitchStateOld != self.ventilationSwitchStateNew)

    # ------------------------------------------------------------------
    # 控制
    # ------------------------------------------------------------------
    def set_old_state(self, switch_name: str) -> None:
        """回滚指定开关的旧状态。"""
        mapping = {
            CONF_LIGHT_SWITCH: "lightSwitchStateOld",
            CONF_WIND_SWITCH: "windSwitchStateOld",
            CONF_VENTILATION_SWITCH: "ventilationSwitchStateOld",
            CONF_WARMING_SWITCH_1: "warmingSwitch1StateOld",
            CONF_WARMING_SWITCH_2: "warmingSwitch2StateOld",
        }
        attr = mapping.get(switch_name)
        if attr is None:
            return
        current = getattr(self, attr)
        setattr(self, attr, CONF_OFF if current == CONF_ON else CONF_ON)

    def toggle_zinguo_switch(self, switch_name: str) -> bool:
        """切换指定开关。（依赖面板自带的互斥逻辑，代码不做干预）"""
        if not self._ensure_login():
            return False

        url = f"{BASE_URL}/wifiyuba/yuBaControl"
        # 纯净的控制数据
        data = {
            "mac": self.mac,
            switch_name: 1,
            "turnOffAll": 0,
            "setParamter": False,
            "action": False,
            "masterUser": self.master_user,
        }

        try:
            resp = requests.put(
                url, json=data, headers=self.build_headers(), timeout=REQUEST_TIMEOUT
            )
            resp.raise_for_status()
            json_data = resp.json()
        except Exception as err:
            _LOGGER.warning("ZINGUO: toggle request failed: %s", err)
            return False

        try:
            result = json_data["result"]
        except Exception as err:
            _LOGGER.warning("ZINGUO: toggle parse failed: %s", err)
            return False

        if result != "设置成功":
            _LOGGER.debug("ZINGUO: toggle not successful: %s", result)
            self.set_old_state(switch_name)
            return False
            
        return True

    def turn_off_all(self) -> bool:
        """一键全关。根据当前状态智能判断需要发送 1 次还是 2 次请求。"""
        if not self._ensure_login():
            return False

        url = f"{BASE_URL}/wifiyuba/yuBaControl"
        data = {
            "mac": self.mac,
            "turnOffAll": 1,
            "setParamter": False,
            "action": "yuBaAction",
            "masterUser": self.master_user,
        }

        # --- 智能判断全关次数 ---
        # 规则：如果暖1和暖2同时开着（高负载），或者总共开了 3 个及以上，主板继电器处理有延迟，需要发 2 次
        heating_count = (1 if self.warmingSwitch1StateNew == CONF_ON else 0) + \
                        (1 if self.warmingSwitch2StateNew == CONF_ON else 0)
        total_on_count = heating_count + \
                         (1 if self.windSwitchStateNew == CONF_ON else 0) + \
                         (1 if self.lightSwitchStateNew == CONF_ON else 0) + \
                         (1 if self.ventilationSwitchStateNew == CONF_ON else 0)

        # 如果两个加热全开，或者总共开了 3 个及以上，强制发 2 次；否则发 1 次。
        need_double_request = True if (heating_count == 2 or total_on_count >= 3) else False
        
        loop_times = 2 if need_double_request else 1
        success = True

        _LOGGER.debug(f"ZINGUO: 全关操作，当前开启数: {total_on_count}，加热数: {heating_count}，计划发送次数: {loop_times}")

        for i in range(loop_times):
            try:
                resp = requests.put(url, json=data, headers=self.build_headers(), timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                json_data = resp.json()
                if json_data.get("result") != "设置成功":
                    success = False
                    _LOGGER.warning(f"ZINGUO: turn_off_all 第 {i+1} 次返回失败: {json_data.get('result')}")
            except Exception as err:
                _LOGGER.warning(f"ZINGUO: turn_off_all 第 {i+1} 次请求异常: {err}")
                success = False
            
            # 如果需要发两次，中间必须等待继电器吸合完成
            if i == 0 and loop_times == 2:
                time.sleep(2.0)

        if success:
            # 成功后，把本地缓存的当前状态全部置为关，防止下次轮询对比时出错
            self.warmingSwitch1StateNew = CONF_OFF
            self.warmingSwitch2StateNew = CONF_OFF
            self.windSwitchStateNew = CONF_OFF
            self.lightSwitchStateNew = CONF_OFF
            self.ventilationSwitchStateNew = CONF_OFF
            
        return success