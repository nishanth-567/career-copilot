// Options page logic for Career Copilot settings
import { clearProfile, hasProfile, loadProfile as loadEncryptedProfile, saveProfile } from "../shared/storage.js";
import { EducationEntry, Profile, ProjectEntry, DEFAULT_PROFILE } from "../shared/profile.js";
import { parseProfileYaml } from "../shared/profile-import.js";
import { loadResume, removeResume, saveResume, UnlockedResume } from "../shared/resume-storage.js";

interface ExperienceEntry {
  id: string;
  company: string;
  title: string;
  startDate: string;
  endDate: string;
  location: string;
  description: string;
  technologies: string[];
  isCurrent: boolean;
}

function escapeHtml(value: string | number | null | undefined): string {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]!);
}

declare global {
  interface Window {
    optionsController: OptionsController;
  }
}

class OptionsController {
  private profile: Profile = structuredClone(DEFAULT_PROFILE);
  private passphrase = "";
  private resume: UnlockedResume | null = null;
  private editorReady = false;
  
  async init(): Promise<void> {
    try {
      this.showGate(await hasProfile());
    } catch (error) {
      this.showGate(false, `Could not read local profile storage: ${(error as Error).message}`);
    }
    document.getElementById("closeOptionsBtn")?.addEventListener("click", () => window.close());
    document.getElementById("unlockButton")?.addEventListener("click", () => this.unlockProfile());
    document.getElementById("importButton")?.addEventListener("click", () => this.importProfile());
  }
  
  private showGate(hasStoredProfile: boolean, message = ""): void {
    document.getElementById("profileGate")?.classList.remove("hidden");
    document.getElementById("profileEditor")?.classList.add("hidden");
    document.getElementById("unlockFields")?.classList.toggle("hidden", !hasStoredProfile);
    document.getElementById("importFields")?.classList.toggle("hidden", hasStoredProfile);
    const title = document.getElementById("gateTitle");
    const description = document.getElementById("gateDescription");
    if (title) title.textContent = hasStoredProfile ? "Unlock local profile" : "Import your local profile";
    if (description && !hasStoredProfile) {
      description.textContent = "Choose your Python profile YAML. It is parsed locally and encrypted on this device with a passphrase you create.";
    }
    this.showGateError(message);
  }

  private showGateError(message: string): void {
    const error = document.getElementById("gateError");
    if (!error) return;
    error.textContent = message;
    error.classList.toggle("hidden", !message);
  }

  private async unlockProfile(): Promise<void> {
    const passphrase = (document.getElementById("existingPassphrase") as HTMLInputElement).value;
    try {
      if (passphrase.length < 12) throw new Error("Passphrase must contain at least 12 characters.");
      const profile = await loadEncryptedProfile(passphrase);
      if (!profile) throw new Error("No saved profile exists. Import your profile YAML first.");
      this.profile = profile;
      this.passphrase = passphrase;
      let resumeWarning = "";
      try {
        this.resume = await loadResume(passphrase);
      } catch (error) {
        this.resume = null;
        resumeWarning = (error as Error).message;
      }
      await this.cacheUnlockedProfile();
      this.openEditor();
      if (resumeWarning) this.showToast(resumeWarning, "warning");
    } catch (error) {
      this.showGateError((error as Error).message);
    }
  }

  private async importProfile(): Promise<void> {
    const file = (document.getElementById("profileFile") as HTMLInputElement).files?.[0];
    const passphrase = (document.getElementById("newPassphrase") as HTMLInputElement).value;
    const confirmation = (document.getElementById("confirmPassphrase") as HTMLInputElement).value;
    try {
      if (!file) throw new Error("Choose a Python profile YAML file.");
      if (passphrase.length < 12) throw new Error("Create a passphrase with at least 12 characters.");
      if (passphrase !== confirmation) throw new Error("The passphrases do not match.");
      this.profile = parseProfileYaml(await file.text());
      await saveProfile(this.profile, passphrase);
      this.passphrase = passphrase;
      this.resume = null;
      await this.cacheUnlockedProfile();
      this.openEditor();
    } catch (error) {
      this.showGateError((error as Error).message);
    }
  }

  private async cacheUnlockedProfile(): Promise<void> {
    const response = await chrome.runtime.sendMessage({
      type: "CACHE_PROFILE",
      profile: this.profile,
      resume: this.resume,
    });
    if (!response?.success) throw new Error(response?.error || "Could not unlock the profile for autofill.");
  }

  private openEditor(): void {
    (document.getElementById("existingPassphrase") as HTMLInputElement).value = "";
    (document.getElementById("newPassphrase") as HTMLInputElement).value = "";
    (document.getElementById("confirmPassphrase") as HTMLInputElement).value = "";
    (document.getElementById("profileFile") as HTMLInputElement).value = "";
    document.getElementById("profileGate")?.classList.add("hidden");
    document.getElementById("profileEditor")?.classList.remove("hidden");
    this.populateForm();
    this.renderResumeStatus();
    if (!this.editorReady) {
      this.setupEventListeners();
      this.editorReady = true;
    }
  }
  
  setupEventListeners(): void {
    const personalFields = ["fullName", "email", "phone"];
    personalFields.forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement;
      el?.addEventListener("input", () => this.updateProfileField(`personal.${id}`, el.value));
    });
    
    const locationFields = ["city", "state", "country", "postalCode"];
    locationFields.forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement;
      el?.addEventListener("input", () => this.updateProfileField(`personal.location.${id}`, el.value));
    });
    
    const linkFields = ["linkedin", "github", "portfolio"];
    linkFields.forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement;
      el?.addEventListener("input", () => this.updateProfileField(`personal.links.${id}`, el.value));
    });
    
    const educationFields = ["institution", "degree", "fieldOfStudy", "graduationYear", "graduationMonth", "cgpa"];
    educationFields.forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement | HTMLSelectElement;
      el?.addEventListener("change", () => this.updateEducationField(id, el.value));
    });
    
    const prefFields = ["salaryMin", "salaryMax", "salaryCurrency", "noticePeriod", "availabilityDate", "visaStatus", "remotePreference", "willingToRelocate"];
    prefFields.forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement | HTMLSelectElement;
      el?.addEventListener("change", () => this.updatePreferenceField(id, el));
    });
    
    document.getElementById("addTechSkillBtn")?.addEventListener("click", () => this.addSkill("technical"));
    document.getElementById("addToolSkillBtn")?.addEventListener("click", () => this.addSkill("tools"));
    document.getElementById("addLanguageBtn")?.addEventListener("click", () => this.addSkill("languages"));
    
    ["techSkillInput", "toolSkillInput", "languageInput"].forEach((id) => {
      const el = document.getElementById(id) as HTMLInputElement;
      el?.addEventListener("keypress", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          const type = id.replace("SkillInput", "").replace("Input", "").toLowerCase();
          if (type === "tech") this.addSkill("technical");
          else if (type === "tool") this.addSkill("tools");
          else this.addSkill("languages");
        }
      });
    });
    
    document.getElementById("addExperienceBtn")?.addEventListener("click", () => this.addExperience());
    document.getElementById("addProjectBtn")?.addEventListener("click", () => this.addProject());

    document.getElementById("targetRoles")?.addEventListener("change", (event) => {
      this.profile.targetRoles = (event.target as HTMLInputElement).value.split(",").map((role) => role.trim()).filter(Boolean);
    });
    document.getElementById("targetLocations")?.addEventListener("change", (event) => {
      this.profile.targetLocations = (event.target as HTMLInputElement).value.split(",").map((location) => location.trim()).filter(Boolean);
    });
    document.getElementById("canonicalAnswers")?.addEventListener("change", (event) => {
      try {
        const parsed: unknown = JSON.parse((event.target as HTMLTextAreaElement).value || "{}");
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          throw new Error("Screening answers must be a JSON object.");
        }
        const entries = Object.entries(parsed);
        if (entries.some((entry) => typeof entry[1] !== "string")) {
          throw new Error("Each saved screening answer must be a string.");
        }
        this.profile.canonicalAnswers = Object.fromEntries(entries) as Record<string, string>;
      } catch (error) {
        this.showToast((error as Error).message, "error");
      }
    });
    
    document.getElementById("saveBtn")?.addEventListener("click", () => this.save());
    document.getElementById("clearBtn")?.addEventListener("click", () => this.clearAll());
    document.getElementById("resumeFile")?.addEventListener("change", () => this.storeSelectedResume());
    document.getElementById("removeResumeBtn")?.addEventListener("click", () => this.deleteResume());
  }

  private async storeSelectedResume(): Promise<void> {
    const input = document.getElementById("resumeFile") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    try {
      this.resume = await saveResume(file, this.passphrase);
      await this.cacheUnlockedProfile();
      this.renderResumeStatus();
      this.showToast("Resume encrypted and saved on this device.", "success");
    } catch (error) {
      this.showToast((error as Error).message, "error");
    } finally {
      input.value = "";
    }
  }

  private async deleteResume(): Promise<void> {
    if (!this.resume || !confirm("Remove the saved resume from this device?")) return;
    try {
      await removeResume();
      this.resume = null;
      await this.cacheUnlockedProfile();
      this.renderResumeStatus();
      this.showToast("Saved resume removed.", "success");
    } catch (error) {
      this.showToast(`Could not remove the saved resume: ${(error as Error).message}`, "error");
    }
  }

  private renderResumeStatus(): void {
    const name = document.getElementById("resumeName");
    const details = document.getElementById("resumeDetails");
    const removeButton = document.getElementById("removeResumeBtn");
    if (name) name.textContent = this.resume?.name || "No resume saved";
    if (details) {
      details.textContent = this.resume
        ? `${(this.resume.size / 1024 / 1024).toFixed(2)} MiB · encrypted on this device`
        : "Choose a PDF, DOC, or DOCX file (maximum 4 MiB).";
    }
    removeButton?.classList.toggle("hidden", !this.resume);
  }
  
  populateForm(): void {
    const p = this.profile;
    
    this.setValue("fullName", p.personal?.fullName);
    this.setValue("email", p.personal?.email);
    this.setValue("phone", p.personal?.phone);
    this.setValue("linkedin", p.personal?.links?.linkedin || "");
    this.setValue("github", p.personal?.links?.github || "");
    this.setValue("portfolio", p.personal?.links?.portfolio || "");
    this.setValue("city", p.personal?.location?.city || "");
    this.setValue("state", p.personal?.location?.state || "");
    this.setValue("country", p.personal?.location?.country || "");
    this.setValue("postalCode", p.personal?.location?.postalCode);
    
    const education = p.education[0];
    this.setValue("institution", education?.institution || "");
    this.setValue("degree", education?.degree || "");
    this.setValue("fieldOfStudy", education?.fieldOfStudy || "");
    this.setValue("graduationYear", education?.endDate?.slice(0, 4) || "");
    this.setValue("graduationMonth", education?.endDate?.slice(5, 7).replace(/^0/, "") || "");
    this.setValue("cgpa", education?.gpa || "");
    
    this.setValue("salaryMin", p.preferences?.salaryExpectation?.min?.toString() || "");
    this.setValue("salaryMax", p.preferences?.salaryExpectation?.max?.toString() || "");
    this.setValue("salaryCurrency", p.preferences?.salaryExpectation?.currency || "USD");
    this.setValue("noticePeriod", p.preferences?.noticePeriodDays?.toString() || "");
    this.setValue("availabilityDate", p.preferences?.availabilityDate || "");
    this.setValue("visaStatus", p.preferences?.visaStatus || "needs_sponsorship");
    this.setValue("remotePreference", p.preferences?.remotePreference || "any");
    this.setValue("targetRoles", p.targetRoles.join(", "));
    this.setValue("targetLocations", p.targetLocations.join(", "));
    this.setValue("canonicalAnswers", JSON.stringify(p.canonicalAnswers, null, 2));
    this.setChecked("willingToRelocate", p.personal?.location?.willingToRelocate);
    
    this.renderSkills("technical", "techSkillsList");
    this.renderSkills("tools", "toolSkillsList");
    this.renderSkills("languages", "languagesList");
    
    this.renderExperience();
    this.renderProjects();
  }
  
  setValue(id: string, value: string | undefined): void {
    const el = document.getElementById(id) as HTMLInputElement | HTMLSelectElement;
    if (el && value !== undefined) el.value = value;
  }
  
  setChecked(id: string, value: boolean | undefined): void {
    const el = document.getElementById(id) as HTMLInputElement;
    if (el) el.checked = !!value;
  }
  
  updateProfileField(path: string, value: any): void {
    const keys = path.split(".");
    let obj: any = this.profile;
    for (let i = 0; i < keys.length - 1; i++) {
      if (!obj[keys[i]]) obj[keys[i]] = {};
      obj = obj[keys[i]];
    }
    obj[keys[keys.length - 1]] = value;
  }

  private updateEducationField(field: string, value: string): void {
    let education = this.profile.education[0];
    if (!education) {
      education = {
        id: `edu_${Date.now()}`,
        institution: "",
        degree: "",
        fieldOfStudy: "",
        startDate: "",
        endDate: "",
        location: ""
      };
      this.profile.education.push(education);
    }
    if (field === "graduationYear" || field === "graduationMonth") {
      const currentParts = education.endDate.split("-");
      const year = field === "graduationYear" ? value : currentParts[0] || "";
      const month = field === "graduationMonth" ? value.padStart(2, "0") : currentParts[1] || "01";
      education.endDate = year ? `${year}-${month}` : "";
    } else if (field === "cgpa") {
      education.gpa = value;
    } else if (field === "institution") {
      education.institution = value;
    } else if (field === "degree") {
      education.degree = value;
    } else if (field === "fieldOfStudy") {
      education.fieldOfStudy = value;
    }
  }

  private updatePreferenceField(field: string, element: HTMLInputElement | HTMLSelectElement): void {
    const value = element instanceof HTMLInputElement && element.type === "checkbox"
      ? element.checked
      : element.value;
    if (field === "willingToRelocate") {
      this.profile.personal.location.willingToRelocate = Boolean(value);
    } else if (field === "salaryCurrency") {
      const current = this.profile.preferences.salaryExpectation || { min: 0, max: 0, currency: "USD" as const };
      this.profile.preferences.salaryExpectation = { ...current, currency: value as "USD" | "INR" | "EUR" | "GBP" };
    } else if (field === "salaryMin" || field === "salaryMax") {
      const current = this.profile.preferences.salaryExpectation || { min: 0, max: 0, currency: "USD" as const };
      const amount = Number(value) || 0;
      this.profile.preferences.salaryExpectation = {
        ...current,
        [field === "salaryMin" ? "min" : "max"]: amount
      };
    } else if (field === "noticePeriod") {
      this.profile.preferences.noticePeriodDays = value === "" ? undefined : Number(value);
    } else if (field === "availabilityDate") {
      this.profile.preferences.availabilityDate = String(value);
    } else if (field === "visaStatus") {
      this.profile.preferences.visaStatus = value as Profile["preferences"]["visaStatus"];
    } else if (field === "remotePreference") {
      this.profile.preferences.remotePreference = value as Profile["preferences"]["remotePreference"];
    }
  }
  
  addSkill(type: "technical" | "tools" | "languages"): void {
    const input = document.getElementById(`${type === "technical" ? "tech" : type === "tools" ? "tool" : "language"}SkillInput`) as HTMLInputElement;
    const value = input?.value.trim();
    if (!value) return;
    
    if (!this.profile.skills[type].includes(value)) {
      this.profile.skills[type].push(value);
      input.value = "";
      this.renderSkills(type, `${type === "technical" ? "tech" : type}SkillsList`);
      this.showToast(`Added ${value}`, "success");
    }
  }
  
  renderExperience(): void {
    const container = document.getElementById("experienceList");
    if (!container) return;
    
    const experiences = this.profile.experience || [];
    container.innerHTML = experiences.map((exp: ExperienceEntry, idx: number) => `
      <div class="section" style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 16px; margin-bottom: 12px;">
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Company</label>
            <input type="text" class="form-input" value="${escapeHtml(exp.company)}" data-exp-id="${escapeHtml(exp.id)}" data-field="company">
          </div>
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Title</label>
            <input type="text" class="form-input" value="${escapeHtml(exp.title)}" data-exp-id="${escapeHtml(exp.id)}" data-field="title">
          </div>
        </div>
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Start Date</label>
            <input type="month" class="form-input" value="${escapeHtml(exp.startDate)}" data-exp-id="${escapeHtml(exp.id)}" data-field="startDate">
          </div>
          <div class="form-group" style="flex: 1;">
            <label class="form-label">End Date</label>
            <input type="month" class="form-input" value="${escapeHtml(exp.endDate !== 'present' ? exp.endDate : '')}" data-exp-id="${escapeHtml(exp.id)}" data-field="endDate">
            <label class="checkbox-label" style="margin-top: 8px;">
              <input type="checkbox" ${exp.isCurrent ? "checked" : ""} data-exp-id="${escapeHtml(exp.id)}" data-field="isCurrent">
              <span>Current position</span>
            </label>
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea class="form-textarea" data-exp-id="${escapeHtml(exp.id)}" data-field="description" rows="3">${escapeHtml(exp.description)}</textarea>
        </div>
        <div class="form-group">
          <label class="form-label">Technologies (comma separated)</label>
          <input type="text" class="form-input" value="${escapeHtml(exp.technologies.join(', '))}" data-exp-id="${escapeHtml(exp.id)}" data-field="technologies" placeholder="React, TypeScript, PostgreSQL">
        </div>
        <div class="btn-row" style="margin-top: 12px; border-top: none; padding-top: 0;">
          <button type="button" class="btn btn-danger" data-delete-exp="${escapeHtml(exp.id)}">Delete</button>
        </div>
      </div>
    `).join("");
    
    document.querySelectorAll<HTMLElement>('[data-exp-id][data-field]').forEach(el => {
      el.addEventListener("change", (e) => {
        const target = e.target as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
        const expId = target.dataset.expId;
        const field = target.dataset.field;
        const value = target.type === "checkbox" ? (target as HTMLInputElement).checked : target.value;
        if (expId && field) this.updateExperience(expId, field, value);
      });
      container.querySelectorAll<HTMLButtonElement>("[data-delete-exp]").forEach((button) => {
        button.addEventListener("click", () => this.removeExperience(button.dataset.deleteExp || ""));
      });
    });
  }
  
  renderProjects(): void {
    const container = document.getElementById("projectsList");
    if (!container) return;
    
    const projects = this.profile.projects || [];
    container.innerHTML = projects.map((proj: ProjectEntry) => `
      <div class="section" style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 16px; margin-bottom: 12px;">
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Project Name</label>
            <input type="text" class="form-input" value="${escapeHtml(proj.name)}" data-proj-id="${escapeHtml(proj.id)}" data-field="name">
          </div>
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Your Role</label>
            <input type="text" class="form-input" value="${escapeHtml(proj.yourRole)}" data-proj-id="${escapeHtml(proj.id)}" data-field="yourRole">
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea class="form-textarea" data-proj-id="${escapeHtml(proj.id)}" data-field="description" rows="3">${escapeHtml(proj.description)}</textarea>
        </div>
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Technologies (comma separated)</label>
            <input type="text" class="form-input" value="${escapeHtml(proj.tools.join(', '))}" data-proj-id="${escapeHtml(proj.id)}" data-field="tools">
          </div>
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Outcome</label>
            <input type="text" class="form-input" value="${escapeHtml(proj.outcome)}" data-proj-id="${escapeHtml(proj.id)}" data-field="outcome">
          </div>
        </div>
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Repo URL</label>
            <input type="url" class="form-input" value="${escapeHtml(proj.repoUrl)}" data-proj-id="${escapeHtml(proj.id)}" data-field="repoUrl">
          </div>
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Demo URL</label>
            <input type="url" class="form-input" value="${escapeHtml(proj.demoUrl)}" data-proj-id="${escapeHtml(proj.id)}" data-field="demoUrl">
          </div>
        </div>
        <div class="field-row">
          <div class="form-group" style="flex: 1;">
            <label class="form-label">Team Size</label>
            <input type="number" class="form-input" value="${escapeHtml(proj.teamSize || '')}" data-proj-id="${escapeHtml(proj.id)}" data-field="teamSize" min="1">
          </div>
        </div>
        <div class="btn-row" style="margin-top: 12px; border-top: none; padding-top: 0;">
          <button type="button" class="btn btn-danger" data-delete-proj="${escapeHtml(proj.id)}">Delete</button>
        </div>
      </div>
    `).join("");
    
    document.querySelectorAll<HTMLElement>('[data-proj-id][data-field]').forEach(el => {
      el.addEventListener("change", (e) => {
        const target = e.target as HTMLInputElement | HTMLTextAreaElement;
        const projId = target.dataset.projId;
        const field = target.dataset.field;
        const value = target.value;
        if (projId && field) this.updateProject(projId, field, value);
      });
      container.querySelectorAll<HTMLButtonElement>("[data-delete-proj]").forEach((button) => {
        button.addEventListener("click", () => this.removeProject(button.dataset.deleteProj || ""));
      });
    });
  }
  
  renderSkills(type: "technical" | "tools" | "languages", containerId: string): void {
    const container = document.getElementById(containerId);
    if (!container) return;
    
    const skills = this.profile.skills[type] || [];
    container.innerHTML = skills.map(skill => `
      <span class="skill-chip ${type === "technical" ? "primary" : ""}">
        ${escapeHtml(skill)}
        <button class="remove" data-skill="${escapeHtml(skill)}" data-type="${type}" aria-label="Remove ${escapeHtml(skill)}">×</button>
      </span>
    `).join("");
    
    container.querySelectorAll<HTMLButtonElement>(".remove").forEach(btn => {
      btn.addEventListener("click", () => this.removeSkill(btn.dataset.type!, btn.dataset.skill!));
    });
  }
  
  removeSkill(type: string, skill: string): void {
    if (type !== "technical" && type !== "tools" && type !== "languages") return;
    this.profile.skills[type] = this.profile.skills[type].filter((item) => item !== skill);
    this.renderSkills(type, `${type === "technical" ? "tech" : type}SkillsList`);
  }
  
  addExperience(): void {
    const newExp: ExperienceEntry = {
      id: `exp_${Date.now()}`,
      company: "",
      title: "",
      startDate: "",
      endDate: "",
      location: "",
      description: "",
      technologies: [],
      isCurrent: false
    };
    this.profile.experience.push(newExp);
    this.renderExperience();
  }
  
  removeExperience(id: string): void {
    this.profile.experience = this.profile.experience.filter((e: ExperienceEntry) => e.id !== id);
    this.renderExperience();
  }
  
  updateExperience(id: string, field: string, value: any): void {
    const exp = this.profile.experience.find((entry) => entry.id === id);
    if (!exp) return;
    if (field === "technologies") exp.technologies = String(value).split(",").map((item) => item.trim()).filter(Boolean);
    else if (field === "isCurrent") {
      exp.isCurrent = Boolean(value);
      exp.endDate = exp.isCurrent ? "present" : "";
    } else if (field === "company" || field === "title" || field === "startDate" || field === "endDate" || field === "location" || field === "description") {
      exp[field] = String(value);
    }
  }
  
  addProject(): void {
    const newProj: ProjectEntry = {
      id: `proj_${Date.now()}`,
      name: "",
      description: "",
      tags: [],
      repoUrl: "",
      demoUrl: "",
      outcome: "",
      tools: [],
      yourRole: "",
      teamSize: null
    };
    this.profile.projects.push(newProj);
    this.renderProjects();
  }
  
  removeProject(id: string): void {
    this.profile.projects = this.profile.projects.filter((project) => project.id !== id);
    this.renderProjects();
  }
  
  updateProject(id: string, field: string, value: any): void {
    const project = this.profile.projects.find((item) => item.id === id);
    if (!project) return;
    if (field === "teamSize") project.teamSize = Number(value) || null;
    else if (field === "tools") project.tools = String(value).split(",").map((item) => item.trim()).filter(Boolean);
    else if (field === "name" || field === "description" || field === "yourRole" || field === "outcome" || field === "repoUrl" || field === "demoUrl") {
      project[field] = String(value);
    }
  }
  
  async save(): Promise<void> {
    try {
      await saveProfile(this.profile, this.passphrase);
      await this.cacheUnlockedProfile();
      this.showToast("Profile saved successfully!", "success");
    } catch (error) {
      this.showToast(`Failed to save profile: ${(error as Error).message}`, "error");
    }
  }
  
  async clearAll(): Promise<void> {
    if (confirm("This will delete all your profile data. Are you sure?")) {
      try {
        const response = await chrome.runtime.sendMessage({ type: "LOCK_PROFILE" });
        if (!response?.success) throw new Error(response?.error || "Could not lock the active profile.");
        await clearProfile();
        await removeResume();
        this.passphrase = "";
        this.resume = null;
        this.profile = structuredClone(DEFAULT_PROFILE);
        this.showGate(false);
      } catch (error) {
        this.showToast(`Could not clear the profile: ${(error as Error).message}`, "error");
      }
    }
  }
  
  showToast(message: string, type: "success" | "error" | "warning" = "success"): void {
    const container = document.getElementById("toastContainer") as HTMLElement;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
  }
  
}

document.addEventListener("DOMContentLoaded", () => {
  window.optionsController = new OptionsController();
  window.optionsController.init();
});