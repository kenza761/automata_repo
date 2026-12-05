import {
  catalog,
  compareAutomata,
  executeOperation,
  renderAutomaton,
} from "./api.js";
import { renderDerivationTrees } from "./tree-renderer.js";

const FAMILY_NAMES = {
  "Relations entre deux automates": "Relations",
};

function element(id) {
  const found = document.getElementById(id);
  if (!found) throw new Error(`Élément d'interface manquant : ${id}`);
  return found;
}

function field(label, control) {
  const wrapper = document.createElement("label");
  wrapper.className = "panel-field";
  wrapper.append(document.createTextNode(label), control);
  return wrapper;
}

function input(type, id, value = "") {
  const control = document.createElement("input");
  control.type = type;
  control.id = id;
  control.value = value;
  control.autocomplete = "off";
  return control;
}

function select(id, multiple = false) {
  const control = document.createElement("select");
  control.id = id;
  control.multiple = multiple;
  return control;
}

function setImage(image, svg) {
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function readableOperationText(result, operation) {
  if (typeof result.value !== "boolean") return result.text;
  if (operation === "accepts") {
    return result.value ? "Le mot est accepté." : "Le mot est refusé.";
  }
  return result.value ? "Oui." : "Non.";
}

function humanFamily(family) {
  return FAMILY_NAMES[family] || family;
}

export class CommandPanel {
  constructor(editor, notify) {
    this.editor = editor;
    this.notify = notify;
    this.families = [];
    this.operations = [];
    this.tabs = [];
    this.activeId = null;
    this.selectedOperation = null;
    this.highlightedIndex = 0;
    this.latestResult = null;
    this.parameterSelects = [];
    this.compareSelectionTouched = { first: false, second: false };
    this.bindEvents();
    this.updateContext(editor.tabs, editor.activeId);
    this.loadCatalog();
  }

  async loadCatalog() {
    try {
      const result = await catalog();
      this.families = result.families;
      this.operations = this.families.flatMap((family) =>
        family.operations.map((operation) => ({
          ...operation,
          family: family.name,
        })),
      );
      this.renderPalette();
      this.updateQuickOperations();
    } catch (error) {
      this.notify(error.message, "error");
    }
  }

  bindEvents() {
    element("all-operations-button").addEventListener("click", () => {
      this.openPalette();
    });
    element("command-close").addEventListener("click", () => {
      element("command-dialog").close();
    });
    element("command-search").addEventListener("input", () => {
      this.highlightedIndex = 0;
      this.renderPalette();
    });
    element("command-search").addEventListener("keydown", (event) => {
      const choices = this.visibleOptions();
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const direction = event.key === "ArrowDown" ? 1 : -1;
        this.highlightedIndex =
          (this.highlightedIndex + direction + choices.length) %
          Math.max(choices.length, 1);
        this.updateHighlightedOption();
      } else if (event.key === "Home" && choices.length) {
        event.preventDefault();
        this.highlightedIndex = 0;
        this.updateHighlightedOption();
      } else if (event.key === "End" && choices.length) {
        event.preventDefault();
        this.highlightedIndex = choices.length - 1;
        this.updateHighlightedOption();
      } else if (event.key === "Enter" && choices.length) {
        event.preventDefault();
        this.chooseOperation(choices[this.highlightedIndex].dataset.operationKey);
      }
    });
    element("command-results").addEventListener("click", (event) => {
      const button = event.target.closest("[data-operation-key]");
      if (button) this.chooseOperation(button.dataset.operationKey);
    });
    element("workbench-close").addEventListener("click", () => {
      element("workbench-panel").hidden = true;
    });
    document.querySelectorAll("[data-workbench-tab]").forEach((button) => {
      button.addEventListener("click", () => {
        this.showWorkbenchTab(button.dataset.workbenchTab);
      });
    });
    document.querySelectorAll(".quick-operations [data-operation-key]").forEach((button) => {
      button.addEventListener("click", () => {
        if (!button.disabled) this.chooseOperation(button.dataset.operationKey);
      });
    });
    element("operation-form").addEventListener("submit", (event) => {
      event.preventDefault();
      this.runOperation();
    });
    element("compare-run").addEventListener("click", () => this.runComparison());
    element("compare-first").addEventListener("change", () => {
      this.compareSelectionTouched.first = true;
    });
    element("compare-second").addEventListener("change", () => {
      this.compareSelectionTouched.second = true;
    });
    element("open-operation-result").addEventListener("click", () => {
      this.openResultAutomaton();
    });
  }

  updateContext(tabs, activeId) {
    this.tabs = tabs.map((tab) => ({ ...tab }));
    this.activeId = activeId;
    const active = this.activeTab();
    element("workbench-context").textContent = active
      ? `${active.name} · ${active.type}`
      : "Aucun automate actif";
    const firstSelect = element("compare-first");
    const secondSelect = element("compare-second");
    const validTabs = this.tabs.filter((tab) => tab.states.length);
    const firstDefault =
      validTabs.find((tab) => tab.id === activeId)?.id ||
      validTabs[0]?.id ||
      activeId;
    const firstPrevious = firstSelect.value;
    const firstId =
      this.compareSelectionTouched.first &&
      this.tabs.some((tab) => tab.id === firstPrevious)
        ? firstPrevious
        : firstDefault;
    const secondDefault =
      validTabs.find((tab) => tab.id !== firstId)?.id ||
      this.tabs.find((tab) => tab.id !== firstId)?.id ||
      "";
    const secondPrevious = secondSelect.value;
    const secondId =
      this.compareSelectionTouched.second &&
      secondPrevious !== firstId &&
      this.tabs.some((tab) => tab.id === secondPrevious)
        ? secondPrevious
        : secondDefault;
    firstSelect.value = "";
    secondSelect.value = "";
    this.populateAutomatonSelect(firstSelect, firstId);
    this.populateAutomatonSelect(secondSelect, secondId);
    this.updateParameterSelects();
    this.updateQuickOperations();
    this.renderPalette();

    if (
      this.selectedOperation &&
      active &&
      !this.selectedOperation.automaton_types.includes(active.type)
    ) {
      this.showWorkbenchTab("operation");
      element("operation-details").hidden = true;
      element("operation-placeholder").hidden = false;
      element("operation-placeholder").textContent =
        "Cette opération n'est pas compatible avec le type actif.";
      this.selectedOperation = null;
    }
  }

  activeTab() {
    return this.tabs.find((tab) => tab.id === this.activeId);
  }

  activeDocument() {
    return this.editor.currentDocument();
  }

  populateAutomatonSelect(control, preferredId) {
    const previous = control.value;
    control.replaceChildren();
    for (const tab of this.tabs) {
      const option = new Option(tab.name, tab.id);
      control.add(option);
    }
    const desired = [previous, preferredId].find((id) =>
      this.tabs.some((tab) => tab.id === id),
    );
    control.value = desired || this.tabs[0]?.id || "";
  }

  updateParameterSelects() {
    const document = this.activeDocument();
    const states = document?.states || [];
    for (const { control, role } of this.parameterSelects) {
      const previous = control.multiple
        ? [...control.selectedOptions].map((option) => option.value)
        : control.value;
      control.replaceChildren();
      if (role === "optional-state") {
        control.add(new Option("Tous les états", ""));
      }
      if (role === "other") {
        this.tabs
          .filter((tab) => tab.id !== this.activeId)
          .forEach((tab) => control.add(new Option(tab.name, tab.id)));
      } else {
        states.forEach((state) => {
          const option = new Option(state.id, state.id);
          control.add(option);
        });
      }

      if (control.multiple) {
        const keep = previous.length ? new Set(previous) : new Set(states.map((s) => s.id));
        [...control.options].forEach((option) => {
          option.selected = keep.has(option.value);
        });
      } else if ([...control.options].some((option) => option.value === previous)) {
        control.value = previous;
      } else if (control.options.length) {
        const usableOption =
          role === "other"
            ? [...control.options].find((option) =>
                this.tabs.some(
                  (tab) => tab.id === option.value && tab.states.length > 0,
                ),
              )
            : null;
        control.value = usableOption?.value || control.options[0].value;
      }
    }
  }

  openPalette() {
    this.showWorkbenchTab("operation");
    const dialog = element("command-dialog");
    if (!dialog.open) dialog.showModal();
    const search = element("command-search");
    search.value = "";
    this.highlightedIndex = 0;
    this.renderPalette();
    search.focus();
  }

  filteredOperations() {
    const document = this.activeDocument();
    if (!document) return [];
    const query = element("command-search").value.trim().toLocaleLowerCase("fr");
    return this.operations.filter(
      (operation) =>
        operation.automaton_types.includes(document.type) &&
        `${operation.key} ${operation.label} ${operation.explanation} ${operation.family}`
          .toLocaleLowerCase("fr")
          .includes(query),
    );
  }

  renderPalette() {
    const container = element("command-results");
    const empty = element("command-empty");
    container.replaceChildren();
    const matches = this.filteredOperations();
    const grouped = new Map();
    for (const operation of matches) {
      if (!grouped.has(operation.family)) grouped.set(operation.family, []);
      grouped.get(operation.family).push(operation);
    }
    for (const [family, operations] of grouped) {
      const heading = document.createElement("h3");
      heading.className = "command-family";
      heading.textContent = humanFamily(family);
      container.append(heading);
      for (const operation of operations) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "operation-option";
        button.dataset.operationKey = operation.key;
        button.setAttribute("role", "option");
        const details = document.createElement("span");
        const label = document.createElement("strong");
        label.textContent = operation.label;
        const explanation = document.createElement("small");
        explanation.textContent = operation.explanation;
        details.append(label, explanation);
        const shortcut = document.createElement("kbd");
        shortcut.textContent = operation.argument_type;
        button.append(details, shortcut);
        container.append(button);
      }
    }
    empty.hidden = matches.length > 0;
    this.highlightedIndex = Math.min(
      this.highlightedIndex,
      Math.max(matches.length - 1, 0),
    );
    this.updateHighlightedOption();
  }

  visibleOptions() {
    return [...element("command-results").querySelectorAll(".operation-option")];
  }

  updateHighlightedOption() {
    const options = this.visibleOptions();
    options.forEach((option, index) => {
      const selected = index === this.highlightedIndex;
      option.setAttribute("aria-selected", String(selected));
      if (selected) option.scrollIntoView({ block: "nearest" });
    });
  }

  chooseOperation(key) {
    const operation = this.operations.find((item) => item.key === key);
    if (!operation) return;
    element("command-dialog").close();
    this.selectedOperation = operation;
    this.latestResult = null;
    this.editor.clearHighlights();
    this.showWorkbenchTab("operation");
    element("operation-placeholder").hidden = true;
    element("operation-details").hidden = false;
    element("operation-family").textContent = humanFamily(operation.family);
    element("operation-title").textContent = operation.label;
    element("operation-explanation").textContent = operation.explanation;
    element("operation-result").hidden = true;
    element("operation-error").hidden = true;
    element("open-operation-result").hidden = true;
    this.buildParameters(operation);
    element("workbench-panel").hidden = false;
  }

  showWorkbenchTab(tabName) {
    element("workbench-panel").hidden = false;
    document.querySelectorAll("[data-workbench-tab]").forEach((button) => {
      const selected = button.dataset.workbenchTab === tabName;
      button.classList.toggle("active", selected);
      button.setAttribute("aria-selected", String(selected));
    });
    for (const name of ["operation", "compare", "regex", "grammar"]) {
      element(`workbench-${name}`).hidden = name !== tabName;
    }
  }

  buildParameters(operation) {
    const container = element("operation-parameters");
    container.replaceChildren();
    this.parameterSelects = [];
    const addSelect = (label, id, role, multiple = false) => {
      const control = select(id, multiple);
      this.parameterSelects.push({ control, role });
      container.append(field(label, control));
      return control;
    };
    const addInput = (label, id, type = "text", value = "") => {
      const control = input(type, id, value);
      container.append(field(label, control));
      return control;
    };

    switch (operation.argument_type) {
      case "optional_state":
        addSelect("État de départ (facultatif)", "argument-state", "optional-state");
        break;
      case "state":
        addSelect("État", "argument-state", "state");
        break;
      case "state_pair": {
        const pair = document.createElement("div");
        pair.className = "pair-fields";
        const first = select("argument-first-state");
        const second = select("argument-second-state");
        this.parameterSelects.push(
          { control: first, role: "state" },
          { control: second, role: "state" },
        );
        pair.append(field("Premier état", first), field("Second état", second));
        container.append(pair);
        break;
      }
      case "states":
        addSelect("États à conserver", "argument-states", "states", true);
        break;
      case "trap_state":
        addInput("Nom de l'état puits (facultatif)", "argument-trap-state");
        break;
      case "other":
        addSelect("Second automate", "argument-other", "other");
        break;
      case "product": {
        addSelect("Second automate", "argument-other", "other");
        const predicate = select("argument-predicate");
        [
          ["union", "Union"],
          ["intersection", "Intersection"],
          ["différence gauche-droite", "Différence gauche − droite"],
          ["différence symétrique", "Différence symétrique"],
        ].forEach(([value, label]) => predicate.add(new Option(label, value)));
        container.append(field("Prédicat du produit", predicate));
        break;
      }
      case "regex": {
        addInput("Expression régulière", "argument-regex");
        const symbols = this.activeDocument()?.input_symbols || [];
        addInput("Alphabet (séparé par des virgules)", "argument-alphabet", "text", symbols.join(", "));
        break;
      }
      case "grammar": {
        const control = document.createElement("textarea");
        control.id = "argument-grammar";
        control.value = element("grammar-editor").value;
        control.spellcheck = false;
        container.append(field("Grammaire régulière", control));
        break;
      }
      case "grammar_word":
        addInput("Mot à dériver", "argument-word", "text", element("grammar-word").value);
        break;
      case "word":
        addInput("Mot", "argument-word");
        break;
      default:
        break;
    }
    this.updateParameterSelects();
  }

  readParameters() {
    const type = this.selectedOperation.argument_type;
    if (type === "optional_state") {
      return { parameters: { state: element("argument-state").value || null } };
    }
    if (type === "state") {
      return { parameters: { state: element("argument-state").value } };
    }
    if (type === "state_pair") {
      return {
        parameters: {
          first_state: element("argument-first-state").value,
          second_state: element("argument-second-state").value,
        },
      };
    }
    if (type === "states") {
      return {
        parameters: {
          states: [...element("argument-states").selectedOptions].map(
            (option) => option.value,
          ),
        },
      };
    }
    if (type === "trap_state") {
      return {
        parameters: {
          trap_state: element("argument-trap-state").value.trim() || null,
        },
      };
    }
    if (type === "other" || type === "product") {
      const tab = this.tabs.find(
        (item) => item.id === element("argument-other").value,
      );
      if (!tab) throw new Error("Choisissez un second automate ouvert.");
      return {
        other: tab,
        parameters:
          type === "product"
            ? { predicate: element("argument-predicate").value }
            : {},
      };
    }
    if (type === "regex") {
      const inputSymbols = element("argument-alphabet")
        .value.split(/[,\s]+/)
        .filter(Boolean);
      return {
        parameters: {
          regex: element("argument-regex").value,
          input_symbols: inputSymbols,
        },
      };
    }
    if (type === "grammar") {
      return { parameters: { grammar: element("argument-grammar").value } };
    }
    if (type === "grammar_word" || type === "word") {
      return { parameters: { word: element("argument-word").value } };
    }
    return { parameters: {} };
  }

  async runOperation() {
    if (!this.selectedOperation) return;
    const button = element("operation-run");
    const errorBox = element("operation-error");
    const resultBox = element("operation-result");
    errorBox.hidden = true;
    resultBox.hidden = true;
    button.disabled = true;
    button.textContent = "Exécution…";
    try {
      const document = this.activeDocument();
      if (!document) throw new Error("Aucun automate actif.");
      const { parameters, other } = this.readParameters();
      const result = await executeOperation(
        document,
        this.selectedOperation.key,
        parameters,
        other,
      );
      const highlights = result.highlighted_states || [];
      const beforeSvg = await renderAutomaton(document);
      const resultSvg =
        result.svg ||
        (highlights.length
          ? await renderAutomaton(document, highlights)
          : beforeSvg);

      setImage(element("operation-before-image"), beforeSvg);
      setImage(element("operation-result-image"), resultSvg);
      element("operation-text").textContent = readableOperationText(
        result,
        this.selectedOperation.key,
      );
      const treeBox = element("tree-result");
      treeBox.hidden = this.selectedOperation.key !== "derivation_trees";
      if (!treeBox.hidden) renderDerivationTrees(treeBox, result.value || []);
      element("open-operation-result").hidden = !result.automaton;
      this.latestResult = {
        automaton: result.automaton,
        operation: this.selectedOperation,
        activeId: this.activeId,
      };
      if (this.editor.activeId === this.activeId && highlights.length) {
        this.editor.setHighlights(highlights);
      } else {
        this.editor.clearHighlights();
      }
      resultBox.hidden = false;
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      button.disabled = false;
      button.textContent = "Exécuter";
    }
  }

  openResultAutomaton() {
    if (!this.latestResult?.automaton) return;
    const { automaton, operation } = this.latestResult;
    const name = `Résultat — ${operation.label}`;
    this.editor.openDocument(automaton, name, { layout: true });
    this.notify(`${name} ouvert dans un nouvel onglet.`, "success");
  }

  updateQuickOperations() {
    const automaton = this.activeDocument();
    for (const button of document.querySelectorAll(
      ".quick-operations [data-operation-key]",
    )) {
      const operation = this.operations.find(
        (item) => item.key === button.dataset.operationKey,
      );
      button.disabled =
        !operation ||
        !automaton ||
        !operation.automaton_types.includes(automaton.type);
    }
  }

  async runComparison() {
    const errorBox = element("compare-error");
    const resultBox = element("compare-result");
    const button = element("compare-run");
    errorBox.hidden = true;
    resultBox.hidden = true;
    button.disabled = true;
    button.textContent = "Comparaison…";
    try {
      const first = this.tabs.find(
        (tab) => tab.id === element("compare-first").value,
      );
      const second = this.tabs.find(
        (tab) => tab.id === element("compare-second").value,
      );
      if (!first || !second) {
        throw new Error("Ouvrez deux automates pour les comparer.");
      }
      if (first.id === second.id) {
        throw new Error("Choisissez deux onglets différents.");
      }
      const comparison = await compareAutomata(first, second);
      const [firstSvg, secondSvg] = await Promise.all([
        renderAutomaton(first),
        renderAutomaton(second),
      ]);
      const counterexample =
        comparison.counterexample === null
          ? "aucun (langages équivalents)"
          : comparison.counterexample === ""
            ? "ε (mot vide)"
            : comparison.counterexample;
      element("compare-text").textContent = [
        `Équivalence des langages : ${comparison.equivalent ? "oui" : "non"}`,
        `Isomorphisme des graphes : ${comparison.isomorphic ? "oui" : "non"}`,
        `Contre-exemple le plus court : ${counterexample}`,
      ].join("\n");
      element("compare-first-caption").textContent = first.name || "Premier automate";
      element("compare-second-caption").textContent = second.name || "Second automate";
      setImage(element("compare-first-image"), firstSvg);
      setImage(element("compare-second-image"), secondSvg);
      resultBox.hidden = false;
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      button.disabled = false;
      button.textContent = "Comparer";
    }
  }
}
