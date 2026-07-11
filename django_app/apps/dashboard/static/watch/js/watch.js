function subdomainsXData(subdomainsList) {
  return {
    subdomains: subdomainsList, // Assume this is passed from Django
    visibleCount: 10, // Initial number of visible items
    showAll: false,
    allSubdomains: [], // for storing all subdomains
    init() {
      this.allSubdomains = this.subdomains;
      this.subdomains = this.subdomains.slice(0, this.visibleCount);
      if (this.subdomains.length > this.visibleCount) {
        this.showAll = true;
      }
    },
    revealAll() {
      this.subdomains = this.allSubdomains;
      this.showAll = false; // Hide the button after revealing all
    },
  };
}

document.addEventListener('alpine:init', () => {
  Alpine.data('subdomainsTable', () => ({
    subdomains: [],
    visibleCount: 10,
    showAll: false,
    allSubdomains: [],
    init() {
      this.allSubdomains = this.subdomains;
      this.subdomains = this.allSubdomains.slice(0, this.visibleCount);
      if (this.allSubdomains.length > this.visibleCount) {
        this.showAll = true;
      }
    },
    revealAll() {
      this.subdomains = this.allSubdomains;
      this.showAll = false;
    }
  }))
})
