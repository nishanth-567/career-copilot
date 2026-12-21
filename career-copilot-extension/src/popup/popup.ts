// Popup UI logic for Career Copilot extension
import { Profile } from "../shared/profile.js";
import { detectPlatform } from "../shared/platform.js";

class PopupController {
  private profile: Profile | null = null;
  private currentTab: chrome.tabs.Tab | null = null;
  private profileError: string | null = null;
  
  async init(): Promise<void> {
    try {
      await this.loadProfile();
    } catch (error) {
      this.profileError = (error as Error).message;
    }
    this.setupEventListeners();
    await this.checkCurrentTab();
    this.updateUI();
  }
  
  async loadProfile(): Promise<void> {
    const response = await chrome.runtime.sendMessage({ type: "GET_PROFILE" });
    this.profile = response?.profile || null;
    this.profileError = response?.error || null;
  }
  
  setupEventListeners() {
    // Fill button
    document.getElementById("fillBtn")?.addEventListener("click", () => this.handleFill());
    
    // Extract job data
    document.getElementById("extractBtn")?.addEventListener("click", () => this.handleExtract());
    
    // Open side panel
    document.getElementById("openSidePanelBtn")?.addEventListener("click", () => this.openSidePanel());
    
    // Settings
    document.getElementById("settingsBtn")?.addEventListener("click", () => this.openSettings());
    
    // Create profile
    document.getElementById("createProfileBtn")?.addEventListener("click", () => this.openSettings());
    
    // Links
    document.getElementById("helpLink")?.addEventListener("click", (e) => { e.preventDefault(); this.openHelp(); });
    document.getElementById("privacyLink")?.addEventListener("click", (e) => { e.preventDefault(); this.openPrivacy(); });
  }
  
  async checkCurrentTab() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    this.currentTab = tab || null;
  }
  
  updateUI() {
    this.updateStatusDot();
    this.updateProfileDisplay();
    this.updateActionButtons();
  }
  
  updateStatusDot() {
    const dot = document.getElementById("statusDot") as HTMLElement;
    const text = document.getElementById("statusText") as HTMLElement;
    
    if (this.profileError) {
      dot.className = "status-dot error";
      text.textContent = this.profileError;
    } else if (this.profile) {
      dot.className = "status-dot connected";
      text.textContent = "Profile loaded";
    } else {
      dot.className = "status-dot warning";
      text.textContent = this.profileError || "Profile locked - click Settings";
    }
  }
  
  updateProfileDisplay() {
    const profileSection = document.getElementById("profileSection") as HTMLElement;
    const noProfileSection = document.getElementById("noProfileSection") as HTMLElement;
    
    if (this.profile) {
      profileSection.classList.remove("hidden");
      noProfileSection.classList.add("hidden");
      this.populateProfileFields();
    } else {
      profileSection.classList.add("hidden");
      noProfileSection.classList.remove("hidden");
    }
  }
  
  populateProfileFields() {
    if (!this.profile) return;
    
    const p = this.profile;
    
    // Avatar initials
    const name = p.personal?.fullName || "User";
    const initials = name.split(" ").map(n => n[0]).join("").toUpperCase().slice(0, 2);
    const avatar = document.getElementById("avatar") as HTMLElement;
    if (avatar) avatar.textContent = initials || "?";
    
    // Profile fields
    const setText = (id: string, value: string | undefined | null, fallback = "Not set") => {
      const el = document.getElementById(id) as HTMLElement;
      if (el) el.textContent = value || fallback;
    };
    
    setText("profileName", p.personal?.fullName);
    setText("profileRole", p.experience[0]?.title || "Career profile");
    setText("profileLocation", p.personal?.location?.city ? `${p.personal.location.city}, ${p.personal.location.country}` : "");
    setText("fieldEmail", p.personal?.email);
    setText("fieldPhone", p.personal?.phone);
    setText("fieldLinkedin", p.personal?.links?.linkedin);
    setText("fieldGithub", p.personal?.links?.github);
    setText("fieldGraduation", p.education[0]?.endDate?.slice(0, 4));
    setText("fieldCgpa", p.education[0]?.gpa);
    
    // Stats
    const expCount = p.experience?.length || 0;
    const skillCount = (p.skills?.technical?.length || 0) + (p.skills?.tools?.length || 0);
    const projCount = p.projects?.length || 0;
    
    const setStat = (id: string, value: number) => {
      const el = document.getElementById(id) as HTMLElement;
      if (el) el.textContent = String(value);
    };
    
    setStat("statExperience", expCount);
    setStat("statSkills", skillCount);
    setStat("statProjects", projCount);
    
    // Skills
    const skillsContainer = document.getElementById("skillsPreview") as HTMLElement;
    if (skillsContainer) {
      skillsContainer.replaceChildren();
      const allSkills = [
        ...(p.skills?.technical || []).slice(0, 6).map(name => ({ name, primary: true })),
        ...(p.skills?.tools || []).slice(0, 4).map(name => ({ name, primary: false }))
      ];
      for (const skill of allSkills) {
        const tag = document.createElement("span");
        tag.className = `skill-tag${skill.primary ? " primary" : ""}`;
        tag.textContent = skill.name;
        skillsContainer.appendChild(tag);
      }
    }
  }
  
  updateActionButtons() {
    const fillBtn = document.getElementById("fillBtn") as HTMLButtonElement;
    const extractBtn = document.getElementById("extractBtn") as HTMLButtonElement;
    
    const canFill = Boolean(this.profile && this.isSupportedTab());
    
    if (fillBtn) {
      fillBtn.disabled = !canFill;
      fillBtn.title = canFill ? "" : "Open an application page on Greenhouse, Lever, or Ashby";
    }
    if (extractBtn) {
      extractBtn.disabled = !this.currentTab?.url?.includes("http");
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
      this.updateActionButtons();
    }
  }

  private isSupportedTab(): boolean {
    if (!this.currentTab?.url) return false;
    try {
      return ["greenhouse", "lever", "ashby"].includes(detectPlatform(this.currentTab.url));
    } catch {
      return false;
    }
  }
  
  async handleExtract() {
    if (!this.currentTab?.id) return;
    
    const btn = document.getElementById("extractBtn") as HTMLButtonElement;
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<svg class="spinner" width="16" height="16" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="3" fill="none" stroke-dasharray="30 60" stroke-linecap="round"><animateTransform attributeName="transform" type="rotate" from="0 12 12" to="360 12 12" dur="1s" repeatCount="indefinite"/></svg> Extracting...`;
    
    try {
      const response = await chrome.tabs.sendMessage(this.currentTab.id!, { type: "EXTRACT_JOB_DATA" });
      if (response?.success) {
        this.showToast("Job data extracted!", "success");
        // Could open side panel with extracted data
      } else {
        throw new Error(response?.error || "Extraction failed");
      }
    } catch (error) {
      this.showToast((error as Error).message, "error");
    } finally {
      btn.innerHTML = originalText;
      btn.disabled = false;
    }
  }
  
  openSidePanel() {
    chrome.sidePanel.open({ windowId: chrome.windows.WINDOW_ID_CURRENT });
  }
  
  openSettings() {
    chrome.runtime.openOptionsPage();
  }
  
  openHelp() {
    chrome.tabs.create({ url: "https://github.com/career-copilot/help" });
  }
  
  openPrivacy() {
    chrome.tabs.create({ url: "https://github.com/career-copilot/privacy" });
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

// Initialize
document.addEventListener("DOMContentLoaded", () => {
  const controller = new PopupController();
  controller.init();
});