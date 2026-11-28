# homeassistant_zinguo
峥果智能浴霸开关是一款使用8266为基础的wifi智能开关，可以使用官方提供的手机APP进行远程状态查询和开关操作。
本插件通过模仿手机APP的登陆、查询、操作行为实现通过HA同步状态信息和远程操作。

![image](zinguo.png)
    
# 峥果智能浴霸开关（B2）Home Assistant 现代化改造总结

## 📌 项目背景
将 2019 年基于旧版 Home Assistant（0.90.1）开发的 `homeassistant_zinguo` 插件，全面重构并适配到最新版本的 Home Assistant 中，并实现纯 UI 配置、强制同步机制、以及自定义 Lovelace 卡片。

---

## 🛠️ 核心代码修改

### 1. `__init__.py`（集成入口与轮询管理）
*   **架构升级**：将同步的 `setup` 替换为 `async_setup` 和 `async_setup_entry`。
*   **异步化**：废弃了 `threading.Thread` 后台线程，改用 `async_track_time_interval` 进行周期轮询。
*   **线程池隔离**：将所有底层网络请求通过 `hass.async_add_executor_job()` 放入线程池执行，防止阻塞 HA 核心事件循环。
*   **强制更新机制（核心优化）**：
    *   新增 `CONF_EVENT_ZINGUO_FORCE_UPDATE` 信号监听。
    *   当用户在 UI 点击开关时，通过 `async_dispatcher_send` 触发该信号。
    *   收到信号后，等待 **2 秒**（给云端和硬件反应时间），立刻主动拉取一次最新状态，解决“点击后几十秒才更新”的问题。
    *   将轮询状态广播改为了**“全量强制覆盖”**，抛弃了旧的 `StateChange` 对比，彻底解决 UI 状态卡死的 Bug。
*   **全关服务**：注册了 `zinguo.turn_off_all` 服务，通过 `await asyncio.sleep(1)` 配合底层执行两次全关。

### 2. `pyzinguo.py`（底层 API 客户端）
*   **按需登录**：取消了 `__init__` 中的主动登录，改为在请求前通过 `_ensure_login()` 按需登录，避免阻塞。
*   **统一超时与异常**：请求增加了 5 秒超时，并用 `try...except` 全局包裹，失败返回 `False` 而不是抛出异常。
*   **智能全关 (`turn_off_all`)**：
    *   根据当前开启的设备数量判断：如果 `heating_count == 2`（双暖同开）或 `total_on_count >= 2`（开启了2个及以上），自动发 **2 次**全关请求，中间加 `time.sleep(1)` 等待继电器吸合，彻底解决高负载下全关不彻底的问题。
    *   全关成功后，手动将内部状态置为 `CONF_OFF`。
*   **互斥逻辑**：根据测试，吹风和排气的互斥由面板硬件自身处理，代码中移除了多余的互斥干预。
*   *(注：尝试过将 BASE_URL 改为 HTTPS 官方域名，因服务器 401 鉴权拦截，暂未启用。)*

### 3. `switch.py` 与 `sensor.py`（实体定义）
*   **UI 接入**：新增 `async_setup_entry` 函数，配合 `manifest.json` 的 `"config_flow": true`，实现纯 UI 添加。
*   **实体类升级**：`SwitchDevice` 升级为 `SwitchEntity`，`Entity` 升级为 `SensorEntity`。
*   **事件监听**：使用 `async_dispatcher_connect` 和 `async_on_remove` 替代旧版的 `hass.bus.listen`。
*   **设备聚合**：在所有实体中增加 `DeviceInfo`，并统一使用 `identifiers={("zinguo", "bath_heater")}`，将所有开关和传感器聚合到一个“峥果浴霸”设备下，解决 HomeKit 找不到设备的报错。
*   **乐观更新**：在 `switch.py` 的 `async_turn_on/off` 中，操作后立刻修改 `self._attr_is_on` 并调用 `async_write_ha_state()`，让 UI 瞬间响应，随后立即发送 `CONF_EVENT_ZINGUO_FORCE_UPDATE` 信号通知后台核对。

### 4. `config_flow.py`（新增）
*   实现了 `ZinguoConfigFlow`，提供 UI 弹窗，让用户输入峥果账号和密码，告别 `configuration.yaml` 配置。

### 5. `manifest.json`
*   设置 `"config_flow": true`，并添加了 `"version": "1.0.0"`。

---

## 🎨 自定义 Lovelace 卡片 (`zinguo-card.js`)

*   **开发位置**：存放于 `config/www/zinguo-card.js`。
*   **视觉设计**：完全复刻了深色毛玻璃背景、六宫格布局、中间半透明幽灵数显、金色高亮激活态。
*   **交互逻辑**：
    *   点亮开关时，图标和文字变黄色；关闭时变蓝色。
    *   右下角“全关”按钮按下时，有缩小动画和金色高亮 0.5 秒的视觉反馈。
*   **可视化配置**：
    *   内置了 `ZinguoBathCardEditor` 类（放在主卡片类前面定义）。
    *   利用 HA 原生的 `<ha-form>` 组件，用户可以直接在 UI 下拉框中选择实体，无需手写 YAML。

## 🚀 安装与使用指南

### 第一部分：安装自定义集成（后端插件）
1. **创建目录**：在你的 Home Assistant 配置目录（`config`）下，确保存在 `custom_components` 文件夹。在里面新建 `zinguo` 文件夹。
2. **复制文件**：将改造后的以下 8 个文件放入 `custom_components/zinguo/` 目录：
   * `__init__.py`
   * `pyzinguo.py`
   * `switch.py`
   * `sensor.py`
   * `config_flow.py`
   * `const.py`
   * `manifest.json`
   * `services.yaml`（空文件即可）
3. **重启 HA**：进入“设置 -> 系统”，点击右上角“重启”。
4. **添加集成**：
   * 进入“设置 -> 设备与服务 -> 添加集成”。
   * 搜索 `Zinguo`，点击进入。
   * 在弹出的 UI 窗口中输入你的峥果 App 账号和密码。
   * 提交后，系统会自动生成 1 个“峥果浴霸”设备，包含 5 个开关和 1 个温度传感器实体。

### 第二部分：安装自定义卡片（前端 UI）
1. **上传 JS 文件**：将 `zinguo-card.js` 文件上传到 `config/www/custom-cards` 目录（如果没有 `custom-cards` 文件夹，请新建一个）。
2. **注册资源**：
   * 进入 HA 仪表盘页面，点击右上角三个点”...“ -> “资源”。
   * 点击右下角“添加资源”。
   * URL 填入 `/local/custom-cards/zinguo-card.js?v=1`（`?v=1` 用于防止浏览器缓存），资源类型选择“JavaScript 模块”。
   * 点击创建。
3. **添加卡片**：
   * 刷新页面，在仪表盘点击“添加卡片”。
   * 搜索 `Zinguo`（或手动输入 `custom:zinguo-bath-card`）。
   * 在弹出的可视化配置界面中，直接下拉选择你的温度实体和对应的 5 个开关实体，点击保存即可。

![image](card.png)


# 注意事项

当前仅支持峥果浴霸开关B2型号，其他型号未经过测试。且当前实现只会取云端的第一台设备，多台设备暂不支持。