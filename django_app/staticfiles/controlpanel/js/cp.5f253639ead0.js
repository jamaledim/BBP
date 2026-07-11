function updatePage(){
    localStorage.controlPanelIndexLastUpdate = Date.now()
    return {
      lastUpdate: getRelativeTime(parseInt(localStorage.controlPanelIndexLastUpdate)),
      pageData: {},
      async update(){
        if (Date.now() - 600000 > this.lastUpdate){
          try {
            url = `${cpIndexUrl}?update=true`
            response = await fetch(url,{
              method:"GET",
              headers: {
                "X-CSRFToken": getCookie('csrftoken')
              }
            })
            data = await response.json()
            if (!response.ok){
              console.error("failed to update page.")
              return
            } else {
              this.pageData = data.data
              localStorage.controlPanelIndexLastUpdate = Date.now()
            }
          } catch(e){
            console.error(e.message)
          }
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
    window[`${name}SelectedOptions`] = []
    return {
      open: false,
      selectedOptions: [],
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
  return { 
    currentVal: config.currentVal,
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
  window[name] = options
  return {
    options: options || [],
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
        this.togleScanType(type)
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
            setInterval(1500, () =>{
              document.location.href = controlPanelIndex
            })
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

function scanHandler(){
  return {
    isOpened: false,
    openedWithKeyboard: false,
    selected: [],
    phase: 'idle', // idle | ready | working

    options: ['Dashboard', 'Messages', 'Favorites'],

    isSelected(option) {
        return this.selected.includes(option);
    },

    toggle(option) {
        if (this.selected.includes(option)) {
            this.selected = this.selected.filter(o => o !== option);
        } else {
            this.selected.push(option);
        }

        // Update phase
        this.phase = this.selected.length > 0 ? 'ready' : 'idle';
    },

    // async runTask() {
    //     this.phase = 'working';
    //     this.isOpened = false;
    //     this.openedWithKeyboard = false;
        
    //     console.log([...this.selected]);
    //     // Simulate task (e.g. API call)
    //     await new Promise(resolve => setTimeout(resolve, 2000));
    //     // Reset everything
    //     this.selected = [];
    //     this.phase = 'idle';
    // },

    onButtonClick() {
        if (this.phase === 'idle') {
            this.isOpened = !this.isOpened;
        } else if (this.phase === 'ready') {
            this.scanNow();
        }
    },

    makePayload(time){
      this.scanPayload = {
        "program_id": programId,
        "scan_type": [...this.selected],
        "scheduled_time": time,
        "scan_parameters": {}
      }
    },

    async scanNow(url){
      this.phase = 'working';
      this.isOpened = false;
      this.openedWithKeyboard = false;
      console.log([...this.selected]);
      this.makePayload(0)
      try{
        let response = fetch(url, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFTOKEN": getCookie("csrftoken")
          },
          body: JSON.stringify(this.scanPayload)
        })
        data = await response?.json()
        if (!response.ok){
          if (data){
            dispatchNotify("danger", "Error", data.message)
          } else {
            dispatchNotify("danger", "Error", "Something went wrong")
          }
        } else{
          dispatchNotify("success", "Success", data.message)
        }
      } catch(e){
        dispatchNotify("danger", "Error", e.message )
      } finally {
        this.selected = [];
        this.phase = 'idle';
      }
    }
  }
}