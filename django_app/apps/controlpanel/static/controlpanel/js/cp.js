function updatePage(){
    const ts = Date.now()
    localStorage.controlPanelIndexLastUpdate = ts
    return {
      lastUpdate: getRelativeTime(ts),
      lastUpdateTs: ts,
      systemState: { activeJobs: 0, queuedJobs: 0 },
      pollingInterval: null,
      init() {
        this.pollingInterval = setInterval(() => this.update(), 10000);
      },
      async update(){
        if (Date.now() - 10000 > this.lastUpdateTs){
          this.lastUpdateTs = Date.now()
          try {
            let response = await fetch(`${cpIndexUrl}?update=true`, {
              method:"GET",
              headers: { "X-CSRFToken": getCookie('csrftoken') }
            })
            let data = await response.json()
            if (response.ok) {
              this.lastUpdate = getRelativeTime(this.lastUpdateTs)
              this.systemState.activeJobs = data.data.active_jobs || 0
              this.systemState.queuedJobs = data.data.queued_jobs || 0
            }
          } catch(e){ console.error(e.message) }
        }
      }
    }
  
  }

  function getCookie(name) {
    const cookies = document.cookie.split('; ');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].split('=');
      if (cookie[0] === name) {
        return cookie[1] || ''; // Return value or empty string if no value
      }
    }
    return null; // Return null if the cookie is not found
  }

  function getRelativeTime(date) {
    const now = new Date();
    const pastDate = new Date(date);
    
    const diffInSeconds = Math.floor((pastDate - now) / 1000);
    const rtf = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
  
    if (Math.abs(diffInSeconds) < 60) {
      return rtf.format(diffInSeconds, 'second');
    }
  
    const diffInMinutes = Math.floor(diffInSeconds / 60);
    if (Math.abs(diffInMinutes) < 60) {
      return rtf.format(diffInMinutes, 'minute');
    }
  
    const diffInHours = Math.floor(diffInMinutes / 60);
    if (Math.abs(diffInHours) < 24) {
      return rtf.format(diffInHours, 'hour');
    }
  
    const diffInDays = Math.floor(diffInHours / 24);
    return rtf.format(diffInDays, 'day');
  }
  async function syncPrograms(action){
    url = programActionsUrl
    try {
      const postData = {
        "action": action
      }
      const response = await fetch(url, {
          method: "POST",
          headers: {
            "X-CSRFToken": getCookie('csrftoken')
          },
          body: JSON.stringify(postData)
      });

      const data = await response.json();

      if (!response.ok) {
          dispatchNotify(
              "danger",
              "Error!",
              data.message || "An error occurred while syncing programs"
          );
          return;
      }

      dispatchNotify(
          "success",
          "Success!",
          data.message || "Programs synced successfully."
      );

      setTimeout(() => {
          location.reload();
      }, 1500);

  } catch (error) {
      dispatchNotify(
          "danger",
          "Error!",
          error.message || "Network error occurred."
      );
  }
  }

  function multiSelect(name) {
    const preSelected = window[`${name}SelectedOptions`] || []
    window[`${name}SelectedOptions`] = preSelected
    return {
      open: false,
      selectedOptions: preSelected,
      toggleOption(option) {
        if (this.selectedOptions.includes(option)) {
          this.selectedOptions = this.selectedOptions.filter(
            (item) => item !== option,
          )
        } else {
          this.selectedOptions.push(option)
        }
        window[`${name}SelectedOptions`] = this.selectedOptions
      },
    }
  }

  // function commaInput() {
  //   return {
  //     input: '',
  //     isValid: true,
  //     validate() {
  //       // Allow alphanumerics, comma, and optional spaces — no leading/trailing/multiple commas
  //       const regex = /^(?!,)(\s*(6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]?\d{1,4})\s*)(,\s*(6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]?\d{1,4})\s*)*$/;
  //       this.isValid = this.input === '' || regex.test(this.input);
  //     }
  //   }
  // }
  function toTitleCase(str) {
    return str.replace(
      /\w\S*/g,
      text => text.charAt(0).toUpperCase() + text.substring(1).toLowerCase()
    );
  }

function counterInput(config, name){
  const existing = window[name] !== undefined ? window[name] : config.currentVal
  return { 
    currentVal: existing,
    minVal: config.minVal, 
    maxVal: config.maxVal, 
    decimalPoints: config.decimalPoints || 0,
    incrementAmount: config.incrementAmount || 1,
    saveCurrentVal(){
      window[name] = this.currentVal
    }
  }
}

function single_dynamic_input(options, name){
  const existing = window[name] || options || []
  window[name] = existing
  return {
    options: existing,
    addInput(){
      this.options.push(""),
      window[name] = this.options
    },
    removeInput(index){
      this.options.splice(index, 1)
      window[name] = this.options
    }
  }
}

  function scanConfig() {
    return {
      scanType: "",
      selectedScanTypes: [],
      subdomainMode: [],
      activeTypes: [],
      headers: [{ key: "", value: "" }],
      ports: "",
      iValidPort: true,
      finalData : {},

      initFromExisting(config) {
        const sub = config.subdomain || {}
        const lives = config.lives || {}
        const http = config.http || {}

        if (sub.modes && sub.modes.length) {
          this.selectedScanTypes.push('subdomain')
          this.scanType = 'subdomain'
          this.subdomainMode = sub.modes
          this.activeTypes = sub.active_types || []
          window.subProvidersSelectedOptions = sub.passive_providers || []
          window.activeResolvers = sub.active_resolvers || []
        }
        if (Object.keys(lives).length) {
          this.selectedScanTypes.push('lives')
          if (!this.scanType) this.scanType = 'lives'
          window.liveResolvers = lives.live_resolvers || []
          window.live_threads = lives.live_threads || 100
        }
        if (Object.keys(http).length) {
          this.selectedScanTypes.push('http')
          if (!this.scanType) this.scanType = 'http'
          this.ports = (http.http_ports || []).join(',')
          window.http_threads = http.http_threads || 10
          if (http.http_headers && http.http_headers.length) {
            this.headers = http.http_headers.map(h => {
              const [key] = Object.keys(h)
              return { key, value: h[key] }
            })
          }
        }
        window.scanScopesSelectedOptions = config.scopes || []
      },

      toggleSection(section) {
        this.isExpanded[section] = !this.isExpanded[section];
      },
      isScanSelected(scanType) {
        return this.selectedScanTypes.includes(scanType);
      },
      toggleActiveType(activeType) {
        if (this.activeTypes.includes(activeType)) {
          this.activeTypes = this.activeTypes.filter(
            (item) => item !== activeType,
          )
        } else {
          this.activeTypes.push(activeType)
        }
      },
      
      validatePortInput() {
        // Allow alphanumerics, comma, and optional spaces — no leading/trailing/multiple commas
        const regex = /^(?!,)(\s*(6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]?\d{1,4})\s*)(,\s*(6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]?\d{1,4})\s*)*$/;
        this.iValidPort = this.ports === '' || regex.test(this.ports);
      },

      togleScanType(type){
        if (this.selectedScanTypes.includes(type)) {
          this.selectedScanTypes = this.selectedScanTypes.filter(
            (item) => item !== type,
          )
        } else {
          this.selectedScanTypes.push(type)
        }
        this.scanType = this.selectedScanTypes.findLast(el => el)
      },

      selectScanType(type) {
        this.scanType = type
        if (!this.selectedScanTypes.includes(type)) {
          this.selectedScanTypes.push(type)
        }
      },

      removeScanType(type) {
        this.selectedScanTypes = this.selectedScanTypes.filter(t => t !== type)
        this.scanType = this.selectedScanTypes.findLast(el => el) || ""
      },

      addActiveResolver() {
        this.bruteResolvers.push("")
      },

      removeActiveResolver(index) {
        this.bruteResolvers.splice(index, 1)
      },

      addLiveResolver() {
        this.liveResolvers.push("")
      },

      removeLiveResolvers(index) {
        this.liveResolvers.splice(index, 1)
      },
      
      addHeader() {
        this.headers.push({ key: "", value: "" })
      },

      removeHeader(index) {
        this.headers.splice(index, 1)
      },

      resetForm() {
        this.scanType = null
        this.selectedScanTypes = []
        this.subdomainMode = []
        this.headers = [{ key: "", value: "" }]
        this.ports = ""
        this.activeTypes = []
        window.activeResolvers = []
        window.liveResolvers = []
        window.subProvidersSelectedOptions = []
      },

      submitForm() {

        const formData = {
          scanTypes: this.selectedScanTypes,
          subdomainMode: this.subdomainMode,
          liveResolvers: window.liveResolvers,
          httpHeaders: this.headers || {},
          httpPorts: this.ports,
          activeTypes: this.activeTypes,
          activeResolvers: window.activeResolvers,
          scopes: window.scanScopesSelectedOptions,
          passiveProviders: window.subProvidersSelectedOptions,
          liveThreads: window.live_threads,
          httpThreads: window.http_threads,
        }

        if (formData.scopes.length === 0){
          dispatchNotify("danger", "Error", "Scope is required")
          return;
        }

        if (formData.scanTypes.includes("subdomain")){
          if( formData.subdomainMode.length === 0 ){
            dispatchNotify("danger", "Error", "Enumeration mode is required for subdomain scan.")
            return;
          } else if(formData.subdomainMode.includes("passive") && formData.passiveProviders.length === 0 ){
            dispatchNotify("danger", "Error", "Select at least one provider for passive scan.")
            return;
          } else if(formData.subdomainMode.includes("active")){
            if( !formData.activeTypes ){
              dispatchNotify("danger", "Error", "Select at least one type for active scan.")
              return;
            } else if ( formData.activeResolvers.length === 0 ){
              dispatchNotify("danger", "Error", "Provide at least one resolver for active scan.")
              return;
            }
          }
        }

        if (formData.scanTypes.includes("lives")){
          if ( formData.liveResolvers.length === 0 ){
            dispatchNotify("danger", "Error", "Provide at least one resolver for lives scan.")
            return;
          } else if(!formData.liveThreads){
            dispatchNotify("danger", "Error", "Select number of threads for lives scan.")
            return;
          }
        }

        if (formData.scanTypes.includes("http")){
          if(!formData.httpPorts){
            dispatchNotify("danger", "Error", "Provide at least one port for http scan.")
            return;
          } else if(!formData.httpThreads){
            dispatchNotify("danger", "Error", "Select number of threads for http scan.")
            return;
          }
        }

        let subdomainConfig = {}
        let livesConfig = {}
        let httpConfig = {}

        if (formData.scanTypes.includes("subdomain")){
          subdomainConfig.modes = formData.subdomainMode

          if (formData.subdomainMode.includes("passive")){
            Object.assign(subdomainConfig, {
              "passive_providers": formData.passiveProviders
            })
          } 
          if(formData.subdomainMode.includes("active")){
            Object.assign(subdomainConfig, {
              "active_types": formData.activeTypes,
              "active_resolvers": formData.activeResolvers
            })
          }
        }

        if (formData.scanTypes.includes("lives")){
          Object.assign(livesConfig, {
            "live_resolvers": formData.liveResolvers,
            "live_threads": formData.liveThreads
          })
        }


        if (formData.scanTypes.includes("http")){
          formatted_http_headers = formData.httpHeaders.filter(item => {
            for (const [key, value] of Object.entries(item)) {
              if (key !== "" && value !== "") {
                return true; // Keep this item
              }
            }
            return false; // Filter out items with empty key or value
          }).map(parsed_header => ({ [parsed_header.key]: parsed_header.value }))

          Object.assign(httpConfig, {
            "http_ports": formData.httpPorts.split(",").map(item => parseInt(item)).filter(item=>item),
            "http_threads": formData.httpThreads,
            "http_headers": formatted_http_headers // [{"user-agent":"xuz"}] for x in y
          })
        }

        let fdata = {
          "program_id": programId,
          "scopes": formData.scopes,
          "subdomain": formData.scanTypes.includes("subdomain") ? subdomainConfig : {},
          "lives": formData.scanTypes.includes("lives") ? livesConfig : {},
          "http": formData.scanTypes.includes("http") ? httpConfig : {}
        }

        this.finalData = fdata
        
        this.$dispatch('final-data-ready', { data: this.finalData, selectedScanTypes: this.selectedScanTypes })
      }
    }
  }

function modalHandler(){
  return {
    formConfirmed: false,
    isModalOpen: false,
    finalData: {},
    isDataReady: false,

    initModal(data){
      this.selectedScanTypes = data.selectedScanTypes
      this.finalData = data.data
      this.isModalOpen = true
      this.isDataReady = true
      console.log(this.finalData)
    },

    async submitForm(){
      if (this.formConfirmed){
        this.isSubmiting = true
        try {
          let response = await fetch(createJobUrl, {
            method: "POST",
            headers: {
              "X-CSRFToken": getCookie('csrftoken'),
              "Content-Type": "application/json"
            },
            credentials: "same-origin",
            body: JSON.stringify(this.finalData)
          })
    
          let data = await response.json()
    
          if (!response.ok){
            if( data ){
              dispatchNotify("danger", "Error", data.message)
            } else {
              dispatchNotify("danger", "Error", "Something went wrong!")
            }
          } else {
            dispatchNotify("success", "Success", data.message)
            setTimeout(() => {
              document.location.href = controlPanelIndex
            }, 1500)
          }
        } catch (e){
          dispatchNotify("danger", "Error", e.message)
        }
      }
    }
  }
}

  /*
  finalData = {
    "scopes": ["x.example.com", "y.example.com"], // may have more elements
    "subdomain": {
        "passive_providers": ["crtsh", "subfinder"], // may have more elements
        "active_types": ["dynamic", "static"], // just these two elements
        "active_resolvers": ["1.1.1.1", "8.8.8.8"], // may have more elements
    },
    "lives": {// may be an empty object
      "live_resolvers": ["1.1.1.1", "8.8.4.4"], // may have more elements
      "live_threads": "500"
    },
    "http": {
      "http_ports": "80,443,8443", // dynamic list of comma separated values
      "http_threads": "10",
      "http_headers": { // object with dynamic elements may be an empty object
        "X-Custom": "Custom header"
      }
    }
  }
  */

function programCard(programId, config, lastScanIso, nextScanIso) {
  return {
    programId: programId,
    config: config,
    showActions: false,
    showHistory: false,
    hasActiveJob: false,
    hasQueuedJob: false,
    currentStep: '',
    statusText: '',
    phase: 'idle',
    pollingInterval: null,
    historyJobs: [],
    lastScanText: lastScanIso ? 'Last: ' + new Date(lastScanIso).toLocaleString() : '',

    startPolling() {
      this.checkStatus();
      this.pollingInterval = setInterval(() => this.checkStatus(), 5000);
    },

    async checkStatus() {
      try {
        const resp = await fetch(`/cp/status/${this.programId}/`);
        if (!resp.ok) return;
        const data = await resp.json();
        this.hasActiveJob = !!data.active;
        this.hasQueuedJob = !!data.queued;
        if (data.active) {
          this.currentStep = data.active.current_step || 'Running';
          this.statusText = 'Running: ' + (data.active.current_step || 'scan');
        } else if (data.queued) {
          this.statusText = 'Queued';
        }
        if (this.showHistory) this.loadHistory(false);
      } catch (e) {}
    },

    getConfiguredScanTypes() {
      const types = [];
      const cfg = this.config || {};
      if (cfg.subdomain && cfg.subdomain.modes && cfg.subdomain.modes.length) types.push('subdomain');
      if (cfg.lives && Object.keys(cfg.lives).length) types.push('lives');
      if (cfg.http && Object.keys(cfg.http).length) types.push('http');
      return types;
    },

    openScanModal() {
      const types = this.getConfiguredScanTypes();
      if (types.length === 0) {
        dispatchNotify('danger', 'Error', 'No scan configuration found. Configure the program first.');
        return;
      }
      window.dispatchEvent(new CustomEvent('open-scan-modal', { detail: { programId: this.programId, types } }));
    },

    async loadHistory(toggle = true) {
      if (toggle) this.showHistory = !this.showHistory;
      if (!this.showHistory) return;
      try {
        const resp = await fetch(`/cp/jobs/${this.programId}/`);
        if (!resp.ok) return;
        this.historyJobs = await resp.json();
      } catch (e) {}
    },

    openScheduleModal() {
      const types = this.getConfiguredScanTypes();
      if (types.length === 0) {
        dispatchNotify('danger', 'Error', 'No scan configuration found. Configure the program first.');
        return;
      }
      window.dispatchEvent(new CustomEvent('open-schedule-modal', { detail: { programId: this.programId, types } }));
    },

    async removeJob(scanId) {
      try {
        const resp = await fetch(`/cp/jobs/${scanId}/action/`, {
          method: 'DELETE',
          headers: { 'X-CSRFTOKEN': getCookie('csrftoken') }
        });
        const data = await resp.json();
        if (resp.ok) {
          dispatchNotify('success', 'Removed', data.message);
          this.loadHistory(false);
        } else {
          dispatchNotify('danger', 'Error', data.message);
        }
      } catch (e) { dispatchNotify('danger', 'Error', e.message); }
    },

    async stopJob(scanId) {
      try {
        const resp = await fetch(`/cp/jobs/${scanId}/action/`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
          body: JSON.stringify({ action: 'stop' })
        });
        const data = await resp.json();
        if (resp.ok) {
          dispatchNotify('success', 'Stopped', data.message);
          this.checkStatus();
          this.loadHistory(false);
        } else {
          dispatchNotify('danger', 'Error', data.message);
        }
      } catch (e) { dispatchNotify('danger', 'Error', e.message); }
    },

    formatJobTime(timestamp) {
      if (!timestamp) return '';
      const d = new Date(timestamp);
      return d.toLocaleString();
    },

    getScanTypeLabel(type) {
      return type ? type.replace(/_/g, ' ') : '';
    }
  };
}

function scanModal() {
  return {
    showModal: false,
    selected: [],
    running: false,
    options: [],
    _programId: null,

    init() {
      window.addEventListener('open-scan-modal', (e) => {
        const { programId, types } = e.detail;
        this._programId = programId;
        this.selected = [...types];
        this.options = [
          { value: 'subdomain', label: 'Subdomain', desc: 'Passive & active enumeration' },
          { value: 'lives', label: 'Live Hosts', desc: 'DNS resolution' },
          { value: 'http', label: 'HTTP Services', desc: 'Service probing & technologies' }
        ].filter(o => types.includes(o.value));
        this.showModal = true;
      });
    },

    toggle(value) {
      this.selected = this.selected.includes(value)
        ? this.selected.filter(v => v !== value)
        : [...this.selected, value];
    },

    async confirmScan() {
      if (this.selected.length === 0) return;
      this.running = true;
      try {
        const resp = await fetch(scanTriggerUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
          body: JSON.stringify({ program_id: this._programId, scan_types: this.selected, scheduled_time: 0, scan_parameters: {} })
        });
        const data = await resp.json();
        if (!resp.ok) {
          dispatchNotify('danger', 'Error', data.message || 'Something went wrong');
        } else {
          dispatchNotify('success', 'Success', data.message);
        }
      } catch (e) { dispatchNotify('danger', 'Error', e.message); }
      this.showModal = false;
      this.running = false;
    }
  };
}

function scheduleModal() {
  return {
    showModal: false,
    scheduledDate: '',
    selected: [],
    options: [],
    recurring: false,
    intervalHours: 24,
    _programId: null,

    init() {
      window.addEventListener('open-schedule-modal', (e) => {
        const { programId, types } = e.detail;
        this._programId = programId;
        this.selected = [...types];
        this.recurring = false;
        this.options = [
          { value: 'subdomain', label: 'Subdomain' },
          { value: 'lives', label: 'Live Hosts' },
          { value: 'http', label: 'HTTP Services' }
        ].filter(o => types.includes(o.value));
        this.showModal = true;
        const now = new Date();
        now.setMinutes(now.getMinutes() + 5);
        this.scheduledDate = now.toISOString().slice(0, 16);
      });
    },

    toggle(value) {
      this.selected = this.selected.includes(value)
        ? this.selected.filter(v => v !== value)
        : [...this.selected, value];
    },

    async confirmSchedule() {
      if (this.selected.length === 0) return;
      if (this.recurring) {
        try {
          const resp = await fetch('/cp/scan-periodic', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
            body: JSON.stringify({ program_id: this._programId, scan_types: this.selected, interval_hours: this.intervalHours })
          });
          const data = await resp.json();
          dispatchNotify(resp.ok ? 'success' : 'danger', resp.ok ? 'Scheduled' : 'Error', data.message);
        } catch (e) { dispatchNotify('danger', 'Error', e.message); }
      } else {
        if (!this.scheduledDate) return;
        const ts = new Date(this.scheduledDate).getTime();
        try {
          const resp = await fetch(scanTriggerUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
            body: JSON.stringify({ program_id: this._programId, scan_types: this.selected, scheduled_time: ts, scan_parameters: {} })
          });
          const data = await resp.json();
          dispatchNotify(resp.ok ? 'success' : 'danger', resp.ok ? 'Scheduled' : 'Error', data.message);
        } catch (e) { dispatchNotify('danger', 'Error', e.message); }
      }
      this.showModal = false;
    }
  };
}

function settingsModal() {
  return {
    showModal: false,
    maxActiveJobs: 1,
    discordWebhookUrl: '',
    bxssWebhookUrl: '',
    webhookWebhookUrl: '',
    discordNotifications: true,
    githubTokens: '',
    chaosToken: '',
    subfinderProviderConfig: '',

    init() {
      window.addEventListener('open-settings-modal', async () => {
        try {
          const resp = await fetch('/cp/settings');
          if (resp.ok) {
            const d = await resp.json();
            this.maxActiveJobs = d.max_active_jobs;
            this.discordWebhookUrl = d.scan_discord_webhook_url || '';
            this.bxssWebhookUrl = d.bxss_discord_webhook_url || '';
            this.webhookWebhookUrl = d.webhook_discord_webhook_url || '';
            this.discordNotifications = d.discord_notifications !== 'false';
            this.githubTokens = d.github_tokens || '';
            this.chaosToken = d.chaos_token || '';
            this.subfinderProviderConfig = d.subfinder_provider_config || '';
          }
        } catch (e) {}
        this.showModal = true;
      });
    },

    async saveSettings() {
      try {
        const resp = await fetch('/cp/settings', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
          body: JSON.stringify({
            max_active_jobs: parseInt(this.maxActiveJobs),
            scan_discord_webhook_url: this.discordWebhookUrl,
            bxss_discord_webhook_url: this.bxssWebhookUrl,
            webhook_discord_webhook_url: this.webhookWebhookUrl,
            discord_notifications: this.discordNotifications,
            github_tokens: this.githubTokens,
            chaos_token: this.chaosToken,
            subfinder_provider_config: this.subfinderProviderConfig,
          })
        });
        const data = await resp.json();
        if (resp.ok) {
          dispatchNotify('success', 'Saved', data.message);
        } else {
          dispatchNotify('danger', 'Error', data.message);
        }
      } catch (e) { dispatchNotify('danger', 'Error', e.message); }
      this.showModal = false;
    }
  };
}

function systemUtilsHandler() {
  return {
    utilData: {},
    loading: true,
    pollingInterval: null,

    startPolling() {
      this.fetchData();
      this.pollingInterval = setInterval(() => this.fetchData(), 3000);
    },

    async fetchData() {
      try {
        const resp = await fetch('/cp/system-utils');
        if (resp.ok) {
          this.utilData = await resp.json();
          this.loading = false;
        }
      } catch (e) {}
    }
  };
}

function openSettings() {
  window.dispatchEvent(new CustomEvent('open-settings-modal'));
}

async function scanAll(type) {
    try {
        const resp = await fetch('/cp/scan-all', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
            body: JSON.stringify({ scan_type: type })
        });
        const data = await resp.json();
        dispatchNotify(resp.ok ? 'success' : 'danger', resp.ok ? 'Started' : 'Error', data.message);
    } catch (e) { dispatchNotify('danger', 'Error', e.message); }
}

function scanAllModal() {
    return {
        showModal: false,
        scanType: 'subdomain',
        recurring: false,
        intervalHours: 24,
        init() {
            window.addEventListener('open-scan-all-modal', () => { this.showModal = true; });
        },
        async confirm() {
            try {
                const resp = await fetch('/cp/scan-all', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'X-CSRFTOKEN': getCookie('csrftoken') },
                    body: JSON.stringify({ scan_type: this.scanType })
                });
                const data = await resp.json();
                dispatchNotify(resp.ok ? 'success' : 'danger', resp.ok ? 'Started' : 'Error', data.message);
            } catch (e) { dispatchNotify('danger', 'Error', e.message); }
            this.showModal = false;
        }
    };
}

function openScanAllModal() {
    window.dispatchEvent(new CustomEvent('open-scan-all-modal'));
}