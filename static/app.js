"use strict";

const byId = (id) => document.getElementById(id);
const sections = ["gallery", "inputs", "interview", "review"];
const resume = byId("resume");
const job = byId("job");
const editor = byId("draft");
const templatePicker = byId("template-picker");
const accentPicker = byId("accent-picker");
const useTemplate = byId("use-template");
const samples = templatePicker.querySelectorAll(".sample-page");
const preview = byId("preview");
const questions = byId("questions");
const status = byId("status");
const error = byId("error");
let liveAI = false;
let ready = false;
let busy = false;
let interviewSource;
let exampleLoaded = false;
let galleryDestination = "inputs";

const example = {
  resume: `Asha Rao
Bengaluru, India | asha.rao@example.com

## Professional Summary
Cloud automation engineer focused on self-service infrastructure, configuration management, and virtualization.

## Technical Skills
VMware vSphere, Nutanix AHV, Ansible, PowerShell, GitHub Actions

## Professional Experience
### Cloud Automation Engineer | 2022–Present
Example Infrastructure Services
- Automated virtual machine builds and post-build configuration.
- Maintained CI/CD pipelines for infrastructure workflows.
- Supported Nutanix migrations and validated provisioning changes.

### Infrastructure Engineer | 2019–2022
Example Systems Group
- Maintained VMware clusters and automated routine inventory reporting.
- Built PowerShell scripts to standardize server checks.

## Education
B.E. in Computer Science`,
  job: `Senior Infrastructure Automation Engineer

Build and maintain self-service provisioning across VMware and Nutanix.
Automate post-build configuration with Ansible or PowerShell.
Maintain CI/CD pipelines for infrastructure workflows.
Show experience measuring provisioning time and managing change at scale.`,
  answers: [
    "Designed the VMware VM build workflow and implemented the Ansible post-build tasks for agent installation.",
    "Rolled out the workflow to two data centers and used it for approximately 40 builds per month.",
    "Reduced average provisioning time from three hours to 45 minutes.",
  ],
};

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const failure = await response.json().catch(() => ({}));
    throw new Error(failure.error || "The request failed. Please try again.");
  }
  return response;
}

async function post(path, data) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

function show(section) {
  for (const [index, name] of sections.entries()) {
    const current = name === section;
    byId(name).hidden = !current;
    const step = byId("step-" + (index + 1));
    if (current) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  byId(section + "-title").focus({ preventScroll: true });
}

function report(message) {
  error.textContent = message;
  error.hidden = !message;
  if (message) error.scrollIntoView({ block: "nearest" });
}

async function run(message, operation) {
  if (busy) return;
  busy = true;
  report("");
  status.textContent = message;
  const enabled = Array.from(
    document.querySelectorAll("button:enabled, textarea:enabled, input:enabled")
  );
  for (const control of enabled) control.disabled = true;
  try {
    status.textContent = await operation() || "";
  } catch (failure) {
    status.textContent = "";
    report(failure.message === "Failed to fetch" ? "Could not reach the local app. Check that it is running." : failure.message);
  } finally {
    for (const control of enabled) control.disabled = false;
    busy = false;
  }
}

function displayQuestions(prompts, useExamples) {
  questions.replaceChildren();
  prompts.forEach((question, index) => {
    const wrapper = document.createElement("div");
    const label = document.createElement("label");
    const answer = document.createElement("textarea");
    wrapper.className = "question";
    label.className = "field-label";
    answer.id = "answer-" + index;
    answer.maxLength = 1500;
    answer.placeholder = "Your answer (optional)";
    label.htmlFor = answer.id;
    label.textContent = question;
    if (useExamples) answer.value = example.answers[index];
    wrapper.append(label, answer);
    questions.append(wrapper);
  });
}

function selectedDesign() {
  return {
    template: templatePicker.querySelector("input:checked").value,
    accent: accentPicker.querySelector("input:checked").value,
  };
}

function updatePreviewDesign() {
  const design = selectedDesign();
  Object.assign(preview.dataset, design);
  for (const sample of samples) sample.dataset.accent = design.accent;
  const title = templatePicker.querySelector("input:checked").labels[0].querySelector("strong").textContent;
  const action = galleryDestination === "review" ? "Apply" : "Use";
  useTemplate.textContent = `${action} ${title} template`;
}

function renderResume(target, text, tag = "p") {
  const lines = text.trim().split(/\r?\n/);
  const content = document.createDocumentFragment();
  for (const [index, raw] of lines.entries()) {
    const line = raw.trim();
    if (!line) continue;
    const paragraph = document.createElement(tag);
    if (!index) {
      paragraph.className = "title";
      paragraph.textContent = line;
    } else if (line.startsWith("## ")) {
      paragraph.className = "heading";
      paragraph.textContent = line.slice(3);
    } else if (line.startsWith("### ")) {
      paragraph.className = "role";
      paragraph.textContent = line.slice(4);
    } else if (line.startsWith("- ") || line.startsWith("• ")) {
      paragraph.className = "bullet";
      paragraph.textContent = "• " + line.slice(2);
    } else {
      paragraph.textContent = line;
    }
    paragraph.classList.add("resume-line");
    content.append(paragraph);
  }
  target.replaceChildren(content);
}

function renderNotes(notes) {
  byId("notes-card").hidden = !notes.length;
  byId("notes").replaceChildren(...notes.map((note) => {
    const item = document.createElement("li");
    item.textContent = note;
    return item;
  }));
}

function navigateBack(section) {
  report("");
  status.textContent = "";
  show(section);
}

function openGallery(destination) {
  galleryDestination = destination;
  updatePreviewDesign();
  navigateBack("gallery");
}

for (const sample of samples) renderResume(sample, example.resume, "span");
updatePreviewDesign();
useTemplate.addEventListener("click", () => navigateBack(galleryDestination));
byId("back-gallery").addEventListener("click", () => openGallery("inputs"));
byId("change-design").addEventListener("click", () => openGallery("review"));

byId("sample").addEventListener("click", () => {
  resume.value = example.resume;
  job.value = example.job;
  exampleLoaded = true;
  report("");
  status.textContent = "Example loaded.";
  resume.focus();
});
byId("file").addEventListener("change", (event) => {
  const file = event.currentTarget.files[0];
  event.currentTarget.value = "";
  if (!file) return;
  run("Reading resume…", async () => {
    const extension = file.name.split(".").pop().toLowerCase();
    if (file.size > 5 * 1024 * 1024) throw new Error("Choose a file under 5 MB.");
    const response = await request("/api/import?extension=" + encodeURIComponent(extension), {
      method: "POST",
      body: file,
    });
    resume.value = (await response.json()).text;
    exampleLoaded = false;
    return "Resume imported. Check the extracted text before continuing.";
  });
});
byId("ask").addEventListener("click", () => {
  if (!ready) return;
  run("Generating questions…", async () => {
    const data = {
      resume: resume.value,
      job_description: job.value,
      consent: byId("consent").checked,
    };
    const response = await post("/api/interview", data);
    const { questions: prompts } = await response.json();
    interviewSource = { data, prompts };
    const useExamples = !liveAI && exampleLoaded && data.resume === example.resume &&
      data.job_description === example.job;
    displayQuestions(prompts, useExamples);
    show("interview");
  });
});
byId("back-inputs").addEventListener("click", () => navigateBack("inputs"));
byId("back-interview").addEventListener("click", () => navigateBack("interview"));
byId("draft-button").addEventListener("click", () => {
  run("Creating your draft…", async () => {
    const interview = interviewSource.prompts.map((question, index) => ({
      question,
      answer: byId("answer-" + index).value,
    }));
    const response = await post("/api/draft", { ...interviewSource.data, interview });
    const result = await response.json();
    editor.value = result.draft;
    renderResume(preview, editor.value);
    renderNotes(result.review_notes);
    show("review");
  });
});
editor.addEventListener("input", () => renderResume(preview, editor.value));
templatePicker.addEventListener("change", updatePreviewDesign);
accentPicker.addEventListener("change", updatePreviewDesign);

for (const button of document.querySelectorAll(".export")) {
  button.addEventListener("click", () => {
    run("Preparing download…", async () => {
      const format = button.dataset.format;
      const response = await post("/api/export", { draft: editor.value, format, ...selectedDesign() });
      const blobUrl = URL.createObjectURL(await response.blob());
      const filename = response.headers.get("Content-Disposition").match(/filename="([^"]+)"/)[1];
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 15_000);
      return format === "docx" ? "Word document downloaded." : "PDF downloaded.";
    });
  });
}

async function initialize() {
  try {
    const response = await request("/api/config");
    liveAI = (await response.json()).live_ai;
    byId("mode").textContent = liveAI ? "Live AI" : "Local demo";
    byId("mode").title = liveAI ? "OpenAI generates questions and drafts." : "Uses local rules without calling an AI model.";
    byId("consent-row").hidden = !liveAI;
    ready = true;
    byId("ask").disabled = false;
  } catch {
    byId("mode").textContent = "App unavailable";
    report("Could not check the app configuration. Reload after starting the local server.");
  }
}
initialize();
