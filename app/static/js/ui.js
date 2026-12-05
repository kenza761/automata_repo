import { exportAutomaton, validateAutomaton } from "./api.js";
import { examples } from "./examples.js";
import { AutomatonEditor } from "./editor.js";
import { SimulationController } from "./simulation.js";
import { CommandPanel } from "./command-panel.js";

function element(id) {
  const found = document.getElementById(id);
  if (!found) throw new Error(`Élément d'interface manquant : ${id}`);
  return found;
}

function legacyToEditor(data) {
  if (!Array.isArray(data.states) || !data.states.every((state) => typeof state === "string")) {
    return data;
  }
  const positions = Object.fromEntries(
    data.states.map((id, index) => [
      id,
      {
        x: 180 + 150 * Math.cos((2 * Math.PI * index) / data.states.length),
        y: 170 + 120 * Math.sin((2 * Math.PI * index) / data.states.length),
      },
    ]),
  );
  const edges = new Map();
  for (const [source, paths] of Object.entries(data.transitions || {})) {
    if (data.type === "GNFA") {
      for (const [target, expression] of Object.entries(paths || {})) {
        if (expression === null) continue;
        const key = `${source}\u0000${target}`;
        if (!edges.has(key)) edges.set(key, { source, target, symbols: [] });
        edges.get(key).symbols.push(expression || "ε");
      }
      continue;
    }
    for (const [symbol, rawTargets] of Object.entries(paths || {})) {
      const targets = data.type === "DFA" ? [rawTargets] : rawTargets;
      for (const target of targets) {
        const key = `${source}\u0000${target}`;
        if (!edges.has(key)) edges.set(key, { source, target, symbols: [] });
        edges.get(key).symbols.push(symbol || "ε");
      }
    }
  }
  return {
    type: data.type,
    states: data.states.map((id) => ({ id, ...positions[id] })),
    input_symbols: data.input_symbols || [],
    initial_state: data.initial_state,
    final_states:
      data.type === "GNFA" ? [data.final_state] : data.final_states || [],
    transitions: [...edges.values()],
  };
}

function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function safeFilename(name, extension) {
  const base = name.replace(/[<>:"/\\|?*\u0000-\u001f]/g, "-").trim() || "automate";
  return `${base}.${extension}`;
}

export class EditorUI {
  constructor() {
    this.validationTimer = null;
    this.validationRequest = 0;
    this.toastTimer = null;
    this.editing = null;
    this.editor = new AutomatonEditor(element("cy"), {
      onChange: (document) => {
        this.scheduleValidation(document);
        if (this.simulation) this.simulation.reset();
      },
      onDocumentsChange: (tabs, activeId) => this.renderTabs(tabs, activeId),
      onMessage: (message, tone) => this.showMessage(message, tone),
      onEdit: (request) => this.openEditDialog(request),
    });
    this.simulation = new SimulationController(this.editor, {
      onUpdate: (state) => this.updateSimulationStatus(state),
      onMessage: (message, tone) => this.showMessage(message, tone),
    });
    this.commandPanel = new CommandPanel(
      this.editor,
      (message, tone) => this.showMessage(message, tone),
    );
    this.bindControls();
    this.populateExamples();
    this.restoreHelpCard();
    this.updateTabs();
    this.scheduleValidation(this.editor.currentDocument());
  }

  bindControls() {
    element("tool-select").addEventListener("click", () => this.setTool("select"));
    element("tool-state").addEventListener("click", () => this.setTool("state"));
    element("tool-transition").addEventListener("click", () => this.setTool("transition"));
    element("new-tab-button").addEventListener("click", () => {
      this.editor.createTab(element("type-select").value);
      this.simulation.reset();
    });
    element("type-select").addEventListener("change", (event) => {
      try {
        this.editor.setType(event.target.value);
        this.simulation.reset();
      } catch (error) {
        this.showMessage(error.message, "error");
        this.updateTabs();
      }
    });
    element("second-automaton").addEventListener("change", (event) => {
      this.secondAutomatonId = event.target.value;
    });
    element("run-button").addEventListener("click", () => this.runWord());
    element("step-button").addEventListener("click", () => this.startStepMode());
    element("next-step-button").addEventListener("click", () => this.simulation.advance());
    element("reset-button").addEventListener("click", () => this.resetSimulation());
    element("word-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter") this.runWord();
    });
    element("examples-button").addEventListener("click", () => {
      element("examples-dialog").showModal();
    });
    element("open-button").addEventListener("click", () => element("open-file").click());
    element("open-file").addEventListener("change", (event) => this.openFile(event));
    element("save-button").addEventListener("click", () => this.saveFile());
    element("export-button").addEventListener("click", () => this.exportFile());
    element("help-close").addEventListener("click", () => this.dismissHelpCard());
    element("validation").addEventListener("click", () => {
      const details = element("validation-details");
      details.hidden = !details.hidden;
    });

    document.querySelectorAll("[data-close-dialog]").forEach((button) => {
      button.addEventListener("click", () => button.closest("dialog").close());
    });
    element("state-form").addEventListener("submit", (event) => {
      event.preventDefault();
      this.saveStateDialog();
    });
    element("transition-form").addEventListener("submit", (event) => {
      event.preventDefault();
      this.saveTransitionDialog();
    });
    this.bindKeyboardShortcuts();
  }

  bindKeyboardShortcuts() {
    document.addEventListener("keydown", (event) => {
      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
      if (event.key === "Escape") {
        this.setTool("select");
        return;
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        element("all-operations-button").click();
        return;
      }
      if (typing) return;

      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) this.editor.redo();
        else this.editor.undo();
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "y") {
        event.preventDefault();
        this.editor.redo();
      } else if (event.key === "Delete" || event.key === "Backspace") {
        event.preventDefault();
        this.editor.deleteSelection();
      } else if (event.key.toLowerCase() === "s") {
        this.setTool("state");
      } else if (event.key.toLowerCase() === "t") {
        this.setTool("transition");
      }
    });
  }

  setTool(tool) {
    this.editor.setTool(tool);
    this.updateToolButtons();
    element("canvas-hint").textContent =
      tool === "state"
        ? "Cliquez dans le canevas pour ajouter un état."
        : "Cliquez un état de départ, puis un état d'arrivée.";
    element("canvas-hint").classList.toggle("visible", tool !== "select");
  }

  updateToolButtons() {
    element("tool-select").setAttribute(
      "aria-pressed",
      String(this.editor.tool === "select"),
    );
    element("tool-state").setAttribute(
      "aria-pressed",
      String(this.editor.tool === "state"),
    );
    element("tool-transition").setAttribute(
      "aria-pressed",
      String(this.editor.tool === "transition"),
    );
  }

  renderTabs(tabs, activeId) {
    const container = element("tabs");
    container.replaceChildren();
    for (const tab of tabs) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "tab-button";
      button.classList.toggle("active", tab.id === activeId);
      button.setAttribute("aria-current", tab.id === activeId ? "page" : "false");
      button.textContent = tab.name;
      button.addEventListener("click", () => {
        this.editor.activateTab(tab.id);
        this.simulation.reset();
      });
      container.append(button);
    }
    const active = tabs.find((tab) => tab.id === activeId);
    element("open-count").textContent = active
      ? `${active.name} — ${tabs.length} ouvert${tabs.length === 1 ? "" : "s"}`
      : `${tabs.length} ouvert${tabs.length === 1 ? "" : "s"}`;
    if (active) element("type-select").value = active.type;

    const second = element("second-automaton");
    const previous = second.value;
    second.replaceChildren(new Option("Aucun", ""));
    tabs
      .filter((tab) => tab.id !== activeId)
      .forEach((tab) => second.add(new Option(tab.name, tab.id)));
    if ([...second.options].some((option) => option.value === previous)) {
      second.value = previous;
    }
    this.commandPanel?.updateContext(tabs, activeId);
  }

  updateTabs() {
    this.editor.persistActive();
    this.renderTabs(this.editor.tabs, this.editor.activeId);
  }

  scheduleValidation(document) {
    if (!document) return;
    window.clearTimeout(this.validationTimer);
    const requestId = ++this.validationRequest;
    if (document.states.length === 0) {
      this.renderValidation({
        status: "draft",
        message: "Ajoutez un état pour commencer.",
      });
      return;
    }
    this.validationTimer = window.setTimeout(async () => {
      try {
        const result = await validateAutomaton(document);
        if (requestId === this.validationRequest) this.renderValidation(result);
      } catch (error) {
        if (requestId === this.validationRequest) {
          this.renderValidation({ status: "invalid", errors: [error.message], warnings: [] });
        }
      }
    }, 220);
  }

  renderValidation(result) {
    const pill = element("validation");
    const text = element("validation-text");
    const details = element("validation-details");
    pill.classList.remove("valid", "warning", "invalid");
    const errors = result.errors || [];
    const warnings = result.warnings || [];
    if (result.status === "draft") {
      pill.classList.add("warning");
      text.textContent = "À construire";
    } else if (result.status !== "ok") {
      pill.classList.add("invalid");
      text.textContent = errors.length ? `${errors.length} erreur${errors.length > 1 ? "s" : ""}` : "À corriger";
    } else if (warnings.length) {
      pill.classList.add("warning");
      text.textContent = `${warnings.length} avertissement${warnings.length > 1 ? "s" : ""}`;
    } else {
      pill.classList.add("valid");
      text.textContent = "Valide";
    }
    details.replaceChildren();
    const messages = result.status === "draft"
      ? [result.message]
      : [...errors, ...warnings];
    for (const message of messages) {
      const item = document.createElement("div");
      item.textContent = message;
      details.append(item);
    }
    details.hidden = messages.length === 0;
  }

  populateExamples() {
    const list = element("examples-list");
    for (const example of examples) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "example-item";
      const title = document.createElement("strong");
      title.textContent = example.title;
      const description = document.createElement("span");
      description.textContent = example.description;
      button.append(title, description);
      button.addEventListener("click", async () => {
        try {
          const validation = await validateAutomaton(example.document);
          if (validation.status !== "ok") {
            throw new Error(validation.errors.join(" "));
          }
          this.editor.openDocument(example.document, example.title);
          element("examples-dialog").close();
          this.simulation.reset();
          this.showMessage(`${example.title} ouvert.`, "success");
        } catch (error) {
          this.showMessage(error.message, "error");
        }
      });
      list.append(button);
    }
  }

  openEditDialog(request) {
    if (request.kind === "state") {
      this.editing = request;
      element("state-name").value = request.state.id;
      element("state-initial").checked = request.state.initial;
      element("state-final").checked = request.state.final;
      element("state-dialog").showModal();
      element("state-name").focus();
    } else if (request.kind === "transition" || request.kind === "new-transition") {
      this.editing = request;
      const isNew = request.kind === "new-transition";
      element("transition-title").textContent = isNew
        ? `${request.source} → ${request.target}`
        : "Modifier les étiquettes";
      element("transition-labels").value = isNew ? "" : request.labels;
      const isGnfa = this.editor.currentDocument().type === "GNFA";
      element("transition-note").textContent = isGnfa
        ? "Saisissez une expression régulière (ex. a|b ou a*)."
        : isNew && this.editor.currentDocument().type === "NFA"
          ? "Exemple : a, b ou ε."
          : "Exemple : a, b.";
      element("transition-dialog").showModal();
      element("transition-labels").focus();
    }
  }

  saveStateDialog() {
    try {
      this.editor.updateState(this.editing.state.id, {
        name: element("state-name").value,
        initial: element("state-initial").checked,
        final: element("state-final").checked,
      });
      element("state-dialog").close();
      this.showMessage("État mis à jour.", "success");
    } catch (error) {
      this.showMessage(error.message, "error");
    }
  }

  saveTransitionDialog() {
    try {
      const labels = element("transition-labels").value;
      if (this.editing.kind === "new-transition") {
        this.editor.addTransition(this.editing.source, this.editing.target, labels);
      } else {
        this.editor.updateTransition(this.editing.edgeId, labels);
      }
      element("transition-dialog").close();
      this.showMessage("Transition enregistrée.", "success");
    } catch (error) {
      this.showMessage(error.message, "error");
      element("transition-labels").focus();
    }
  }

  async openFile(event) {
    const [file] = event.target.files || [];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      const editorDocument = legacyToEditor(parsed);
      const validation = await validateAutomaton(editorDocument);
      if (validation.status !== "ok") {
        throw new Error(validation.errors.join(" "));
      }
      this.editor.openDocument(editorDocument, file.name.replace(/\.json$/i, ""));
      this.simulation.reset();
      this.showMessage(`${file.name} ouvert.`, "success");
    } catch (error) {
      this.showMessage(error.message || "Le fichier JSON est invalide.", "error");
    } finally {
      event.target.value = "";
    }
  }

  saveFile() {
    const document = this.editor.currentDocument();
    if (!document) return;
    download(
      new Blob([`${JSON.stringify(document, null, 2)}\n`], {
        type: "application/json",
      }),
      safeFilename(document.name, "json"),
    );
  }

  async exportFile() {
    const document = this.editor.currentDocument();
    const format = element("export-format").value;
    try {
      const blob = await exportAutomaton(document, format);
      download(blob, safeFilename(document.name, format));
      this.showMessage(`Export ${format.toUpperCase()} prêt.`, "success");
    } catch (error) {
      this.showMessage(error.message, "error");
    }
  }

  async runWord() {
    const word = element("word-input").value;
    try {
      element("run-button").disabled = true;
      const result = await this.simulation.run(word);
      this.showMessage(
        result.accepted ? "Le mot est accepté." : "Le mot est refusé.",
        result.accepted ? "success" : "error",
      );
    } catch (error) {
      this.showSimulationError(error);
    } finally {
      element("run-button").disabled = false;
    }
  }

  async startStepMode() {
    const word = element("word-input").value;
    try {
      element("step-button").disabled = true;
      await this.simulation.start(word);
    } catch (error) {
      this.showSimulationError(error);
    } finally {
      element("step-button").disabled = false;
    }
  }

  showSimulationError(error) {
    this.simulation.reset();
    element("run-status").textContent = "Erreur";
    element("run-status").className = "run-status rejected";
    this.showMessage(error.message, "error");
  }

  resetSimulation() {
    element("word-input").value = "";
    this.simulation.reset();
  }

  updateSimulationStatus(state) {
    const status = element("run-status");
    status.textContent = state.status;
    status.className = `run-status ${state.outcome || ""}`;
    element("step-count").textContent = `${state.step}/${state.total}`;
    element("next-step-button").disabled =
      !this.simulation.result || state.step >= state.total;
  }

  dismissHelpCard() {
    element("help-card").classList.add("dismissed");
    try {
      localStorage.setItem("automata-editor-help-dismissed", "true");
    } catch {
      this.showMessage("L'aide est fermée pour cette session.", "info");
    }
  }

  restoreHelpCard() {
    try {
      if (localStorage.getItem("automata-editor-help-dismissed") === "true") {
        element("help-card").classList.add("dismissed");
      }
    } catch {
      element("help-card").classList.remove("dismissed");
    }
  }

  showMessage(message, tone = "info") {
    const toast = element("toast");
    toast.textContent = message;
    toast.className = `toast ${tone === "error" ? "error" : tone === "success" ? "success" : ""}`;
    toast.hidden = false;
    window.clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      toast.hidden = true;
    }, 3400);
  }
}
