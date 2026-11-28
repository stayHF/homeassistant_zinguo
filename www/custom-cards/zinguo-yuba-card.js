// ==========================================
// 第一步：先定义并注册可视化 UI 配置表单编辑器 (Editor)
// ==========================================
class ZinguoBathCardEditor extends HTMLElement {
  setConfig(config) {
    // 【修复】防止 config 为空时报错
    this._config = config || { entities: {} };
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    this.render();
  }

  render() {
    if (!this._hass) return;

    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (schema) => schema.label || schema.name;
      this.appendChild(this._form);
    }

    this._form.hass = this._hass;
    
    this._form.schema = [
      {
        name: "temperature_entity",
        label: "温度传感器实体",
        selector: { entity: { domain: "sensor" } },
      },
      {
        type: "grid",
        name: "",
        schema: [
          { name: "warming1", label: "制暖 I 实体 (可选)", selector: { entity: { domain: "switch" } } },
          { name: "warming2", label: "制暖 II 实体 (可选)", selector: { entity: { domain: "switch" } } },
          { name: "wind", label: "吹风 实体 (可选)", selector: { entity: { domain: "switch" } } },
          { name: "light", label: "照明 实体 (可选)", selector: { entity: { domain: "switch" } } },
          { name: "ventilation", label: "排气 实体 (可选)", selector: { entity: { domain: "switch" } } },
        ],
      },
    ];

    this._form.data = {
      temperature_entity: this._config?.temperature_entity,
      warming1: this._config?.entities?.warming1,
      warming2: this._config?.entities?.warming2,
      wind: this._config?.entities?.wind,
      light: this._config?.entities?.light,
      ventilation: this._config?.entities?.ventilation,
    };

    this._form.removeEventListener("value-changed", this._valueChangedListener);
    this._valueChangedListener = (ev) => {
      const val = ev.detail.value;
      this._config = {
        temperature_entity: val.temperature_entity,
        entities: {
          warming1: val.warming1,
          warming2: val.warming2,
          wind: val.wind,
          light: val.light,
          ventilation: val.ventilation,
        },
      };
      this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config } }));
    };
    this._form.addEventListener("value-changed", this._valueChangedListener);
  }
}

customElements.define("zinguo-bath-card-editor", ZinguoBathCardEditor);


// ==========================================
// 第二步：定义主卡片 (Card)
// ==========================================
class ZinguoBathCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("zinguo-bath-card-editor");
  }

  static getStubConfig() {
    return {
      temperature_entity: "sensor.xi_shou_jian_wen_du",
      entities: {
        warming1: "switch.zhi_nuan_1",
        warming2: "switch.zhi_nuan_2",
        wind: "switch.chui_feng",
        light: "switch.zhao_ming",
        ventilation: "switch.pai_qi",
      },
    };
  }

  setConfig(config) {
    if (!config.entities) {
      throw new Error("请配置至少一个开关实体");
    }
    this.config = config;
    this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    
    const entities = this.config.entities || {};
    const tempEntity = this.config.temperature_entity || "sensor.xi_shou_jian_wen_du";
    const temp = hass.states[tempEntity] ? hass.states[tempEntity].state : "--";

    const isActive = (entityId) => {
      return hass.states[entityId] && hass.states[entityId].state === "on";
    };

    const btnClass = (entityId) => {
      return isActive(entityId) ? "btn active" : "btn";
    };

    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; font-family: var(--paper-font-body1_-_font-family, sans-serif); }
        .card { background: var(--ha-card-background, #1c1c1e); border-radius: 24px; padding: 16px; box-shadow: var(--ha-card-box-shadow, 0px 10px 30px rgba(0,0,0,0.6)); color: white; }
        .header { display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; background: #2c2c2e; border-radius: 16px; margin-bottom: 16px; }
        .header-left { display: flex; align-items: center; gap: 12px; }
        .header-icon { color: #a8a8a8; font-size: 24px; display: flex; }
        .header-text { display: flex; flex-direction: column; }
        .header-text span:first-child { font-size: 13px; color: #a8a8a8; }
        .header-text span:last-child { font-size: 15px; font-weight: bold; }
        .header-temp { font-size: 28px; font-weight: bold; color: #ffd60a; }
        .header-temp span { font-size: 16px; color: #a8a8a8; }
        
        .panel { display: grid; grid-template-columns: 1fr 1fr 1fr; grid-template-rows: 1fr 1fr; gap: 12px; background: #000; padding: 16px; border-radius: 20px; position: relative; border: 1px solid #2a2a2a; }
        .ghost-display { position: absolute; top: 0; left: 0; width: 100%; height: 100%; display: flex; justify-content: center; align-items: center; pointer-events: none; }
        .ghost-display span { font-size: 52px; font-weight: 300; color: #fff; opacity: 0.08; font-family: 'Courier New', monospace; letter-spacing: 2px; }
        
        .btn { display: flex; flex-direction: column; align-items: center; justify-content: center; background: #1c1c1e; border-radius: 16px; padding: 16px 4px; z-index: 2; border: 1px solid #3a3a3c; cursor: pointer; transition: all 0.3s; user-select: none; }
        .btn:hover { background: #2c2c2e; transform: translateY(-2px); }
        
        .btn-icon { color: #32ade6; margin-bottom: 8px; transition: color 0.3s; --mdc-icon-size: 26px; }
        .btn-text { font-size: 13px; color: #fff; transition: color 0.3s; }
        
        .btn.active { border: 1px solid #ffd60a; box-shadow: 0 0 15px rgba(255, 214, 10, 0.15); background: #252422; }
        .btn.active .btn-icon, .btn.active .btn-text { color: #ffd60a; }
        
        .btn-all .btn-icon, .btn-all .btn-text { color: #ff453a !important; }
        
        .btn-all:active {
          border: 1px solid #ffd60a;
          box-shadow: 0 0 15px rgba(255, 214, 10, 0.15);
          background: #252422;
          transform: scale(0.95);
        }
        .btn-all:active .btn-icon, .btn-all:active .btn-text { color: #ffd60a !important; }
      </style>
      <div class="card">
        <div class="header">
          <div class="header-left">
            <!-- 使用标准的 ha-icon 渲染温度计 -->
            <div class="header-icon"><ha-icon icon="mdi:home-thermometer-outline"></ha-icon></div>
            <div class="header-text"><span>浴室环境</span><span>设备在线</span></div>
          </div>
          <div class="header-temp">${temp}<span>°C</span></div>
        </div>
        <div class="panel">
          <div class="ghost-display"><span>${temp}</span></div>
          
          <div class="${btnClass(entities.warming1)}" data-entity="${entities.warming1}">
            <ha-icon class="btn-icon" icon="mdi:weather-sunny"></ha-icon>
            <div class="btn-text">制暖 I</div>
          </div>
          <div class="${btnClass(entities.wind)}" data-entity="${entities.wind}">
            <ha-icon class="btn-icon" icon="mdi:fan"></ha-icon>
            <div class="btn-text">吹风</div>
          </div>
          <div class="${btnClass(entities.warming2)}" data-entity="${entities.warming2}">
            <ha-icon class="btn-icon" icon="mdi:weather-sunny"></ha-icon>
            <div class="btn-text">制暖 II</div>
          </div>
          
          <div class="${btnClass(entities.light)}" data-entity="${entities.light}">
            <ha-icon class="btn-icon" icon="mdi:lightbulb"></ha-icon>
            <div class="btn-text">照明</div>
          </div>
          <div class="${btnClass(entities.ventilation)}" data-entity="${entities.ventilation}">
            <ha-icon class="btn-icon" icon="mdi:refresh"></ha-icon>
            <div class="btn-text">排气</div>
          </div>
          <div class="btn btn-all" id="all-off-btn">
            <ha-icon class="btn-icon" icon="mdi:power"></ha-icon>
            <div class="btn-text">全关</div>
          </div>
        </div>
      </div>
    `;

    this.shadowRoot.querySelectorAll(".btn[data-entity]").forEach(btn => {
      btn.addEventListener("click", () => {
        const entityId = btn.getAttribute("data-entity");
        if (entityId && entityId !== "undefined") {
          this._hass.callService("switch", "toggle", { entity_id: entityId });
        }
      });
    });

    const allOffBtn = this.shadowRoot.getElementById("all-off-btn");
    if (allOffBtn) {
      allOffBtn.addEventListener("click", () => {
        allOffBtn.classList.add("active");
        this._hass.callService("zinguo", "turn_off_all", {});
        setTimeout(() => {
          allOffBtn.classList.remove("active");
        }, 500);
      });
    }
  }
}

customElements.define("zinguo-bath-card", ZinguoBathCard);