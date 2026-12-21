// Platform detection and field mapping for ATS platforms

export type Platform = "greenhouse" | "lever" | "workday" | "ashby" | "linkedin" | "indeed" | "generic" | "unknown";

export interface PlatformConfig {
  name: Platform;
  domains: string[];
  selectors: {
    form: string;
    submit: string;
    firstName: string[];
    lastName: string[];
    email: string[];
    phone: string[];
    linkedin: string[];
    github: string[];
    portfolio: string[];
    resume: string[];
    coverLetter: string[];
    address: string[];
    city: string[];
    state: string[];
    zip: string[];
    country: string[];
    workAuth: string[];
    visaStatus: string[];
    salary: string[];
    noticePeriod: string[];
    gender: string[];
    ethnicity: string[];
    veteran: string[];
    disability: string[];
    pronouns: string[];
    customQuestions: string;
  };
  fileUpload: {
    selector: string;
    multiple: boolean;
  };
  multiStep?: {
    nextButton: string;
    stepIndicator: string;
    isLastStep: () => boolean;
  };
  iframe?: string;
}

export const PLATFORM_CONFIGS: Record<Platform, PlatformConfig> = {
  greenhouse: {
    name: "greenhouse",
    domains: ["boards.greenhouse.io", "greenhouse.io"],
    selectors: {
      form: "form#apply_form, form.application_form",
      submit: "button[type='submit']#submit_app, button[data-testid='submit-application']",
      firstName: ["#first_name", "input[name='first_name']", "input[id*='first_name']"],
      lastName: ["#last_name", "input[name='last_name']", "input[id*='last_name']"],
      email: ["#email", "input[name='email']", "input[type='email']"],
      phone: ["#phone", "input[name='phone']", "input[type='tel']"],
      linkedin: ["#linkedin", "input[name*='linkedin']", "input[placeholder*='linkedin']"],
      github: ["#github", "input[name*='github']", "input[placeholder*='github']"],
      portfolio: ["#portfolio", "input[name*='portfolio']", "input[placeholder*='portfolio']"],
      resume: ["input[type='file'][name*='resume']", "input[type='file'][id*='resume']", "input[type='file'][accept*='pdf']"],
      coverLetter: ["input[type='file'][name*='cover']", "input[type='file'][name*='letter']"],
      address: ["#address", "input[name*='address']", "textarea[name*='address']"],
      city: ["#city", "input[name*='city']"],
      state: ["#state", "input[name*='state']", "select[name*='state']"],
      zip: ["#zip", "input[name*='zip']", "input[name*='postal']"],
      country: ["#country", "select[name*='country']", "input[name*='country']"],
      workAuth: ["input[name*='work_auth']", "select[name*='work_auth']", "input[name*='authorized']"],
      visaStatus: ["select[name*='visa']", "input[name*='visa']", "select[name*='immigration']"],
      salary: ["input[name*='salary']", "input[name*='compensation']", "input[placeholder*='salary']"],
      noticePeriod: ["input[name*='notice']", "select[name*='notice']"],
      gender: ["select[name*='gender']", "input[name*='gender']"],
      ethnicity: ["select[name*='ethnicity']", "input[name*='ethnicity']", "select[name*='race']"],
      veteran: ["select[name*='veteran']", "input[name*='veteran']"],
      disability: ["select[name*='disability']", "input[name*='disability']"],
      pronouns: ["input[name*='pronoun']", "select[name*='pronoun']"],
      customQuestions: ".application_question, .field_with_errors, [data-testid*='question']"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: false
    }
  },
  lever: {
    name: "lever",
    domains: ["jobs.lever.co", "lever.co"],
    selectors: {
      form: "form.application-form, form[data-test='application-form']",
      submit: "button[type='submit'][data-test='submit-application']",
      firstName: ["input[name='firstName']", "input[name='first_name']"],
      lastName: ["input[name='lastName']", "input[name='last_name']"],
      email: ["input[name='email']", "input[type='email']"],
      phone: ["input[name='phone']", "input[type='tel']"],
      linkedin: ["input[name='urls[LinkedIn]']", "input[name='linkedin']"],
      github: ["input[name='urls[GitHub]']", "input[name='github']"],
      portfolio: ["input[name='urls[Portfolio]']", "input[name='portfolio']"],
      resume: ["input[type='file'][name='resume']", "input[type='file'][name='cv']"],
      coverLetter: ["input[type='file'][name='coverLetter']", "input[type='file'][name='cover_letter']"],
      address: ["input[name='address']", "textarea[name='address']"],
      city: ["input[name='city']"],
      state: ["input[name='state']", "select[name='state']"],
      zip: ["input[name='zip']", "input[name='postal']"],
      country: ["select[name='country']", "input[name='country']"],
      workAuth: ["select[name='workAuth']", "input[name='work_auth']"],
      visaStatus: ["select[name='visaStatus']", "input[name='visa_status']"],
      salary: ["input[name='salary']", "input[name='compensation']"],
      noticePeriod: ["input[name='noticePeriod']", "select[name='notice_period']"],
      gender: ["select[name='gender']", "input[name='gender']"],
      ethnicity: ["select[name='ethnicity']", "select[name='race']"],
      veteran: ["select[name='veteranStatus']", "input[name='veteran']"],
      disability: ["select[name='disabilityStatus']", "input[name='disability']"],
      pronouns: ["input[name='pronouns']"],
      customQuestions: ".application-question, .custom-question, [data-qa*='question']"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: false
    }
  },
  workday: {
    name: "workday",
    domains: ["myworkdayjobs.com", "workday.com"],
    selectors: {
      form: "div[data-automation-id='applyFlow'] iframe, form[data-automation-id='applyForm']",
      submit: "button[data-automation-id='submitButton']",
      firstName: ["input[data-automation-id='firstName']", "input[name='firstName']"],
      lastName: ["input[data-automation-id='lastName']", "input[name='lastName']"],
      email: ["input[data-automation-id='email']", "input[type='email']"],
      phone: ["input[data-automation-id='phone']", "input[type='tel']"],
      linkedin: ["input[data-automation-id='linkedin']", "input[name='linkedin']"],
      github: ["input[data-automation-id='github']", "input[name='github']"],
      portfolio: ["input[data-automation-id='portfolio']", "input[name='portfolio']"],
      resume: ["input[data-automation-id='resume']", "input[type='file'][data-automation-id*='resume']"],
      coverLetter: ["input[data-automation-id='coverLetter']", "input[type='file'][data-automation-id*='cover']"],
      address: ["input[data-automation-id='address']", "textarea[data-automation-id='address']"],
      city: ["input[data-automation-id='city']"],
      state: ["input[data-automation-id='state']", "select[data-automation-id='state']"],
      zip: ["input[data-automation-id='postalCode']", "input[name='zip']"],
      country: ["select[data-automation-id='country']"],
      workAuth: ["select[data-automation-id='workAuth']", "input[data-automation-id='workAuth']"],
      visaStatus: ["select[data-automation-id='visaStatus']", "input[data-automation-id='visaStatus']"],
      salary: ["input[data-automation-id='salary']", "input[data-automation-id='compensation']"],
      noticePeriod: ["input[data-automation-id='noticePeriod']", "select[data-automation-id='noticePeriod']"],
      gender: ["select[data-automation-id='gender']"],
      ethnicity: ["select[data-automation-id='ethnicity']", "select[data-automation-id='race']"],
      veteran: ["select[data-automation-id='veteranStatus']"],
      disability: ["select[data-automation-id='disabilityStatus']"],
      pronouns: ["input[data-automation-id='pronouns']"],
      customQuestions: "[data-automation-id*='question'], [data-automation-id*='prompt']"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: true
    },
    multiStep: {
      nextButton: "button[data-automation-id='nextButton'], button[data-automation-id='continueButton']",
      stepIndicator: "[data-automation-id='stepIndicator']",
      isLastStep: () => {
        const nextBtn = document.querySelector("button[data-automation-id='nextButton'], button[data-automation-id='continueButton']");
        return !nextBtn || nextBtn.hasAttribute("disabled");
      }
    },
    iframe: "iframe[src*='myworkdayjobs.com'], iframe[src*='workday.com']"
  },
  ashby: {
    name: "ashby",
    domains: ["ashbyhq.com", "jobs.ashbyhq.com"],
    selectors: {
      form: "form[data-testid='application-form'], form.application-form",
      submit: "button[type='submit'][data-testid='submit-application']",
      firstName: ["input[name='firstName']", "input[data-testid='firstName']"],
      lastName: ["input[name='lastName']", "input[data-testid='lastName']"],
      email: ["input[name='email']", "input[type='email']"],
      phone: ["input[name='phone']", "input[type='tel']"],
      linkedin: ["input[name='linkedin']", "input[data-testid='linkedin']"],
      github: ["input[name='github']", "input[data-testid='github']"],
      portfolio: ["input[name='portfolio']", "input[data-testid='portfolio']"],
      resume: ["input[type='file'][name='resume']", "input[type='file'][data-testid='resume']"],
      coverLetter: ["input[type='file'][name='coverLetter']", "input[type='file'][data-testid='coverLetter']"],
      address: ["input[name='address']", "textarea[name='address']"],
      city: ["input[name='city']"],
      state: ["input[name='state']", "select[name='state']"],
      zip: ["input[name='zip']", "input[name='postal']"],
      country: ["select[name='country']"],
      workAuth: ["select[name='workAuth']", "input[name='work_auth']"],
      visaStatus: ["select[name='visaStatus']", "input[name='visa_status']"],
      salary: ["input[name='salary']", "input[name='compensation']"],
      noticePeriod: ["input[name='noticePeriod']", "select[name='notice_period']"],
      gender: ["select[name='gender']"],
      ethnicity: ["select[name='ethnicity']", "select[name='race']"],
      veteran: ["select[name='veteranStatus']"],
      disability: ["select[name='disabilityStatus']"],
      pronouns: ["input[name='pronouns']"],
      customQuestions: "[data-testid*='custom-question'], .custom-question"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: false
    }
  },
  linkedin: {
    name: "linkedin",
    domains: ["linkedin.com/jobs"],
    selectors: {
      form: "form.jobs-apply-form, form.artdeco-card",
      submit: "button[aria-label='Submit application'], button.jobs-apply-button",
      firstName: ["input[name='firstName']", "input[id*='firstName']"],
      lastName: ["input[name='lastName']", "input[id*='lastName']"],
      email: ["input[type='email']", "input[name='email']"],
      phone: ["input[type='tel']", "input[name='phone']"],
      linkedin: [],
      github: [],
      portfolio: [],
      resume: ["input[type='file'][accept*='pdf']", "input[type='file'][name*='resume']"],
      coverLetter: ["input[type='file'][name*='cover']"],
      address: [],
      city: [],
      state: [],
      zip: [],
      country: [],
      workAuth: ["select[name*='workAuth']", "select[name*='visa']"],
      visaStatus: ["select[name*='visa']", "select[name*='workAuth']"],
      salary: ["input[name*='salary']"],
      noticePeriod: [],
      gender: [],
      ethnicity: [],
      veteran: [],
      disability: [],
      pronouns: [],
      customQuestions: ".fb-dash-form-element, .artdeco-text-input--input"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: true
    }
  },
  indeed: {
    name: "indeed",
    domains: ["indeed.com"],
    selectors: {
      form: "form#applyForm, form[data-testid='apply-form']",
      submit: "button[type='submit'][data-testid='submit-button']",
      firstName: ["input[name='firstName']", "input[name='first_name']"],
      lastName: ["input[name='lastName']", "input[name='last_name']"],
      email: ["input[name='email']", "input[type='email']"],
      phone: ["input[name='phone']", "input[type='tel']"],
      linkedin: ["input[name='linkedin']"],
      github: ["input[name='github']"],
      portfolio: ["input[name='portfolio']"],
      resume: ["input[type='file'][name='resume']", "input[type='file'][accept*='pdf']"],
      coverLetter: ["input[type='file'][name='coverLetter']"],
      address: ["input[name='address']", "textarea[name='address']"],
      city: ["input[name='city']"],
      state: ["input[name='state']", "select[name='state']"],
      zip: ["input[name='zip']", "input[name='postal']"],
      country: ["select[name='country']"],
      workAuth: ["select[name='workAuth']"],
      visaStatus: ["select[name='visaStatus']"],
      salary: ["input[name='salary']"],
      noticePeriod: [],
      gender: [],
      ethnicity: [],
      veteran: [],
      disability: [],
      pronouns: [],
      customQuestions: "[data-testid*='question'], .question-field"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: true
    }
  },
  generic: {
    name: "generic",
    domains: [],
    selectors: {
      form: "form",
      submit: "button[type='submit'], input[type='submit']",
      firstName: ["input[name*='first']", "input[id*='first']", "input[placeholder*='first']"],
      lastName: ["input[name*='last']", "input[id*='last']", "input[placeholder*='last']"],
      email: ["input[type='email']", "input[name*='email']"],
      phone: ["input[type='tel']", "input[name*='phone']"],
      linkedin: ["input[name*='linkedin']", "input[placeholder*='linkedin']"],
      github: ["input[name*='github']", "input[placeholder*='github']"],
      portfolio: ["input[name*='portfolio']", "input[placeholder*='portfolio']"],
      resume: ["input[type='file'][accept*='pdf']", "input[type='file'][name*='resume']"],
      coverLetter: ["input[type='file'][name*='cover']", "input[type='file'][name*='letter']"],
      address: ["input[name*='address']", "textarea[name*='address']"],
      city: ["input[name*='city']"],
      state: ["input[name*='state']", "select[name*='state']"],
      zip: ["input[name*='zip']", "input[name*='postal']"],
      country: ["select[name*='country']", "input[name*='country']"],
      workAuth: ["select[name*='work']", "input[name*='work']"],
      visaStatus: ["select[name*='visa']", "input[name*='visa']"],
      salary: ["input[name*='salary']", "input[name*='compensation']"],
      noticePeriod: ["input[name*='notice']"],
      gender: ["select[name*='gender']"],
      ethnicity: ["select[name*='ethnicity']", "select[name*='race']"],
      veteran: ["select[name*='veteran']"],
      disability: ["select[name*='disability']"],
      pronouns: ["input[name*='pronoun']"],
      customQuestions: "[class*='question'], [class*='custom'], [data-testid*='question']"
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: true
    }
  },
  unknown: {
    name: "unknown",
    domains: [],
    selectors: {
      form: "form",
      submit: "button[type='submit']",
      firstName: [],
      lastName: [],
      email: [],
      phone: [],
      linkedin: [],
      github: [],
      portfolio: [],
      resume: [],
      coverLetter: [],
      address: [],
      city: [],
      state: [],
      zip: [],
      country: [],
      workAuth: [],
      visaStatus: [],
      salary: [],
      noticePeriod: [],
      gender: [],
      ethnicity: [],
      veteran: [],
      disability: [],
      pronouns: [],
      customQuestions: ""
    },
    fileUpload: {
      selector: "input[type='file']",
      multiple: true
    }
  }
};

export function detectPlatform(url: string): Platform {
  try {
    const hostname = new URL(url).hostname.toLowerCase();
    if (hostname === "boards.greenhouse.io" || hostname === "job-boards.greenhouse.io") return "greenhouse";
    if (hostname === "jobs.lever.co") return "lever";
    if (hostname === "jobs.ashbyhq.com") return "ashby";
    return "unknown";
  } catch {
    return "unknown";
  }
}

export function getConfig(platform: Platform): PlatformConfig {
  return PLATFORM_CONFIGS[platform] || PLATFORM_CONFIGS.unknown;
}

export function getIframeSelector(platform: Platform): string | null {
  const config = getConfig(platform);
  return config.iframe || null;
}

export function isMultiStep(platform: Platform): boolean {
  const config = getConfig(platform);
  return !!config.multiStep;
}