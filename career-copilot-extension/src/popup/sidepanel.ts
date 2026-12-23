// Side panel logic for Career Copilot extension
import { detectPlatform } from "../shared/platform.js";
import { Profile } from "../shared/profile.js";

interface JobData {
  title: string;
  company: string;
  location: string;
  type: string;
  url: string;
}

interface FillResult {
  filled: any[];
  skipped: any[];
  confidence: number;
}

class SidePanelController {
  private profile: Profile | null = null;
  private currentJob: JobData | null = null;
  private currentTab: chrome.tabs.Tab | null = null;
  
  async init() {
    try {
      await this.loadProfile();
    } catch (error) {
      this.showToast((error as Error).message, "error");
    }
    this.setupEventListeners();
    await this.detectCurrentJob();
    this.updateUI();
  }
  
  async loadProfile() {
    const response = await chrome.runtime.sendMessage({ type: "GET_PROFILE" });
    this.profile = response?.profile || null;
  }
  
  setupEventListeners() {
    document.getElementById("closeBtn")?.addEventListener("click", () => window.close());
    document.getElementById("fillBtn")?.addEventListener("click", () => this.handleFill());
    document.getElementById("editProfileBtn")?.addEventListener("click", () => this.openSettings());
    document.getElementById("openSettingsBtn")?.addEventListener("click", () => this.openSettings());
    document.getElementById("closeBtn")?.addEventListener("click", () => window.close());
  }
  
  async detectCurrentJob() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    this.currentTab = tab || null;
    if (!tab?.url) return;
    
    // Try to extract job data from page
    try {
      const response = await chrome.tabs.sendMessage(tab.id!, { type: "EXTRACT_JOB_DATA" });
      if (response?.success && response.job) {
        this.currentJob = response.job;
        this.showJobSection(response.job);
      } else {
        // Fallback: detect from URL
        const platform = detectPlatform(tab.url!);
        if (["greenhouse", "lever", "ashby"].includes(platform)) {
          this.currentJob = {
            title: "Job Application",
            company: new URL(tab.url!).hostname,
            location: "Unknown",
            type: "unknown",
            url: tab.url!
          };
          this.showJobSection(this.currentJob);
        }
      }
    } catch {
      // Content script not ready
    }
  }
  
  showJobSection(job: JobData) {
    document.getElementById("noJobSection")?.classList.add("hidden");
    document.getElementById("jobSection")?.classList.remove("hidden");
    document.getElementById("fillSection")?.classList.remove("hidden");
    
    document.getElementById("detectedTitle")!.textContent = job.title;
    document.getElementById("detectedCompany")!.textContent = job.company;
    document.getElementById("locationText")!.textContent = job.location;
    document.getElementById("typeText")!.textContent = job.type.charAt(0).toUpperCase() + job.type.slice(1);
    
    // Update profile preview
    if (this.profile) {
      document.getElementById("profileName")!.textContent = this.profile.personal?.fullName || "Your Name";
      document.getElementById("spName")!.textContent = this.profile.personal?.fullName || "Your Name";
      document.getElementById("spRole")!.textContent = this.profile.experience[0]?.title || "Career profile";
      const skills = [...(this.profile.skills?.technical || []).slice(0, 5)].join(", ");
      document.getElementById("spSkills")!.textContent = `Skills: ${skills}...`;
    }
    
    document.getElementById("profileSection")?.classList.remove("hidden");
  }
  
  updateUI() {
    const profileSection = document.getElementById("profileSection");
    const noProfileSection = document.getElementById("noProfileSection");
    const fillSection = document.getElementById("fillSection");
    const jobSection = document.getElementById("jobSection");
    const noJobSection = document.getElementById("noJobSection");
    
    if (this.profile) {
      document.getElementById("profileName")!.textContent = this.profile.personal?.fullName || "Your Name";
      document.getElementById("spName")!.textContent = this.profile.personal?.fullName || "Your Name";
      document.getElementById("spRole")!.textContent = this.profile.experience[0]?.title || "Career profile";
      const skills = [...(this.profile.skills?.technical || []).slice(0, 5)].join(", ");
      document.getElementById("spSkills")!.textContent = `Skills: ${skills}...`;
      document.getElementById("profileSection")?.classList.remove("hidden");
      document.getElementById("fillSection")?.classList.remove("hidden");
      document.getElementById("noProfileSection")?.classList.add("hidden");
    } else {
      document.getElementById("profileSection")?.classList.add("hidden");
      document.getElementById("fillSection")?.classList.add("hidden");
      document.getElementById("noProfileSection")?.classList.remove("hidden");
    }
    
    if (this.currentJob) {
      jobSection?.classList.remove("hidden");
      noJobSection?.classList.add("hidden");
    } else {
      jobSection?.classList.add("hidden");
      noJobSection?.classList.remove("hidden");
    }
  }
  
  async handleFill() {
    if (!this.currentTab?.id) return;
    
    const btn = document.getElementById("fillBtn") as HTMLButtonElement;
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<svg class="spinner" width="16" height="16" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="3" fill="none" stroke-dasharray="30 60" stroke-linecap="round"><animateTransform attributeName="transform" type="rotate" from="0 12 12" to="360 12 12" dur="1s" repeatCount="indefinite"/></svg> Filling...`;
    
    try {
      const response = await chrome.tabs.sendMessage(this.currentTab.id!, { type: "FILL" });
      if (response?.success) {
        this.showToast("Form filled successfully!", "success");
      } else {
        throw new Error(response?.error || "Fill failed");
      }
    } catch (error) {
      this.showToast((error as Error).message, "error");
    } finally {
      btn.innerHTML = originalText;
      btn.disabled = false;
    }
  }
  
  openSettings() {
    chrome.runtime.openOptionsPage();
  }
  
  showToast(message: string, type: "success" | "error" | "warning" = "success") {
    const container = document.getElementById("toastContainer") as HTMLElement;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const controller = new SidePanelController();
  controller.init();
});