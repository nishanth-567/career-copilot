// Profile types - matches the CLI profile structure
export interface Profile {
  personal: {
    fullName: string;
    email: string;
    phone: string;
    location: {
      city: string;
      state: string;
      country: string;
      postalCode?: string;
      willingToRelocate: boolean;
    };
    links: {
      linkedin: string;
      github: string;
      portfolio?: string;
      twitter?: string;
    };
  };
  experience: WorkExperience[];
  education: EducationEntry[];
  projects: ProjectEntry[];
  targetRoles: string[];
  targetLocations: string[];
  skills: {
    technical: string[];
    tools: string[];
    languages: string[];
  };
  documents: {
    resume: FileSystemHandle | null;
    coverLetter?: FileSystemHandle | null;
  };
  preferences: {
    salaryExpectation?: { min: number; max: number; currency: "USD" | "INR" | "EUR" | "GBP" };
    visaStatus: "" | "citizen" | "green_card" | "h1b" | "opt" | "needs_sponsorship";
    noticePeriodDays?: number;
    remotePreference: "remote" | "hybrid" | "onsite" | "any";
    availabilityDate?: string;
    pronouns?: string;
    veteranStatus?: boolean;
    disabilityStatus?: boolean;
  };
  canonicalAnswers: Record<string, string>;
}

export interface WorkExperience {
  id: string;
  company: string;
  title: string;
  startDate: string; // YYYY-MM
  endDate: string | "present";
  location: string;
  description: string;
  technologies: string[];
  isCurrent: boolean;
}

export interface EducationEntry {
  id: string;
  institution: string;
  degree: string;
  fieldOfStudy: string;
  startDate: string; // YYYY-MM
  endDate: string; // YYYY-MM
  gpa?: string;
  location: string;
  honors?: string[];
}

export interface ProjectEntry {
  id: string;
  name: string;
  description: string;
  tags: string[];
  repoUrl: string;
  demoUrl: string;
  outcome: string;
  tools: string[];
  yourRole: string;
  teamSize: number | null;
}

export interface ProfileStorage {
  profile: Profile | null;
  lastUpdated: number;
  version: number;
}

export const DEFAULT_PROFILE: Profile = {
  personal: {
    fullName: "",
    email: "",
    phone: "",
    location: { city: "", state: "", country: "", willingToRelocate: false },
    links: { linkedin: "", github: "", portfolio: "", twitter: "" }
  },
  experience: [],
  education: [],
  projects: [],
  targetRoles: [],
  targetLocations: [],
  skills: { technical: [], tools: [], languages: [] },
  documents: { resume: null, coverLetter: null },
  preferences: {
    visaStatus: "",
    noticePeriodDays: undefined,
    remotePreference: "any",
    availabilityDate: undefined,
  },
  canonicalAnswers: {}
};

export const PROFILE_STORAGE_KEY = "career_copilot_profile";
export const PROFILE_VERSION = 1;