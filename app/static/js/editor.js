const TYPES = new Set(["DFA", "NFA", "GNFA"]);

const clone = (value) => JSON.parse(JSON.stringify(value));

function isDecoration(element) {
  return element.hasClass("ui-decoration");
}

export class AutomatonEditor {
  constructor(container, { onChange, onDocumentsChange, onMessage, onEdit }) {
    this.onChange = onChange;
    this.onDocumentsChange = onDocumentsChange;
    this.onMessage = onMessage;
    this.onEdit = onEdit;
    this.tool = "select";
    this.pendingSource = null;
    this.undoStack = [];
    this.redoStack = [];
    this.edgeCounter = 0;
    this.tabs = [];
    this.activeId = null;
    this.cy = window.cytoscape({
      container,
      elements: [],
      minZoom: 0.25,
      maxZoom: 2.5,
      wheelSensitivity: 0.18,
      boxSelectionEnabled: true,
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            width: 52,
            height: 52,
            "background-color": "#ffffff",
            "border-color": "#9ca7bd",
            "border-width": 2,
            color: "#333b4c",
            "font-size": 13,
            "font-weight": 600,
            "text-valign": "center",
            "text-halign": "center",
            "text-wrap": "wrap",
            "text-max-width": 80,
            "z-index": 10,
          },
        },
        {
          selector: "node.final-ring",
          style: {
            label: "",
            width: 66,
            height: 66,
            "background-opacity": 0,
            "border-color": "#7d8ce7",
            "border-width": 2,
            "events": "no",
            "z-index": 1,
          },
        },
        {
          selector: "node.initial-marker",
          style: {
            label: "",
            width: 1,
            height: 1,
            "background-opacity": 0,
            opacity: 0,
            "events": "no",
          },
        },
        {
          selector: "node.active-state",
          style: {
            "background-color": "#fff2bf",
            "border-color": "#e3aa3c",
            "border-width": 4,
          },
        },
        {
          selector: "node.transition-source",
          style: { "border-color": "#687bed", "border-width": 4 },
        },
        {
          selector: "edge[label]",
          style: {
            label: "data(label)",
            width: 2,
            "line-color": "#929db4",
            "target-arrow-color": "#929db4",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            "control-point-step-size": 52,
            "font-size": 11,
            color: "#586176",
            "text-background-color": "#f8f9fc",
            "text-background-opacity": 0.94,
            "text-background-padding": 3,
            "text-rotation": "none",
            "arrow-scale": 0.9,
            "z-index": 2,
          },
        },
        {
          selector: "edge.initial-edge",
          style: {
            width: 2,
            "line-color": "#858fa8",
            "target-arrow-color": "#858fa8",
          },
        },
        {
          selector: "edge.active-transition",
          style: {
            width: 4,
            "line-color": "#e1a328",
            "target-arrow-color": "#e1a328",
            "z-index": 2,
          },
        },
        {
          selector: "edge:selected",
          style: {
            width: 4,
            "line-color": "#687bed",
            "target-arrow-color": "#687bed",
          },
        },
      ],
      layout: { name: "preset" },
    });

    this.bindCanvasEvents();
    this.createTab("DFA");
  }

  bindCanvasEvents() {
    this.cy.on("tap", (event) => {
      if (event.target !== this.cy) return;
      if (this.tool === "state") this.addState(event.position);
      if (this.tool === "transition") this.cancelPendingTransition();
    });

    this.cy.on("tap", "node", (event) => {
      if (this.tool === "transition") {
        this.selectTransitionEndpoint(event.target.id());
      }
    });

    this.cy.on("dbltap", "node", (event) => {
      if (this.tool === "select") {
        this.onEdit({ kind: "state", state: this.stateDetails(event.target) });
      }
    });

    this.cy.on("dbltap", "edge", (event) => {
      if (this.tool === "select" && !event.target.hasClass("ui-decoration")) {
        this.onEdit({
          kind: "transition",
          edgeId: event.target.id(),
          labels: event.target.data("symbols").join(", "),
        });
      }
    });

    this.cy.on("cxttap", "node, edge", (event) => {
      if (!isDecoration(event.target)) this.deleteElement(event.target);
    });

    this.cy.on("grab", "node", (event) => {
      if (!isDecoration(event.target)) this.recordUndo();
    });

    this.cy.on("position", "node", (event) => {
      if (!isDecoration(event.target)) this.syncDecorations(event.target);
    });

    this.cy.on("free", "node", (event) => {
      if (!isDecoration(event.target)) this.emitChange();
    });
  }

  createTab(type = "DFA", document = null) {
    if (!TYPES.has(type)) throw new Error("Type d'automate inconnu.");
    this.persistActive();
    const number = this.tabs.filter((tab) => tab.type === type).length + 1;
    const tab = document
      ? {
          ...clone(document),
          id: `tab-${Date.now()}-${this.tabs.length}`,
          name: document.name || `${type} ${number}`,
          type,
        }
      : {
          id: `tab-${Date.now()}-${this.tabs.length}`,
          name: `${type} ${number}`,
          type,
          states: [],
          initial_state: null,
          final_states: [],
          transitions: [],
          input_symbols: [],
        };
    this.tabs.push(tab);
    this.activateTab(tab.id);
  }

  openDocument(document, name = "", { layout = false } = {}) {
    if (!TYPES.has(document?.type) || !Array.isArray(document.states)) {
      throw new Error("Ce fichier ne contient pas un automate éditeur reconnu.");
    }
    this.createTab(document.type, { ...document, name: name || document.name });
    if (layout && this.realNodes().length) {
      this.realNodes()
        .union(this.realEdges())
        .layout({
          name: "breadthfirst",
          directed: true,
          roots: this.cy.getElementById(document.initial_state),
          padding: 60,
          spacingFactor: 1.4,
          animate: false,
        })
        .run();
      this.realNodes().forEach((node) => this.syncDecorations(node));
      this.persistActive();
      this.emitChange();
    }
  }

  activateTab(id) {
    this.persistActive();
    const tab = this.tabs.find((item) => item.id === id);
    if (!tab) return;
    this.activeId = id;
    this.undoStack = [];
    this.redoStack = [];
    this.renderDocument(tab);
    this.onDocumentsChange(this.tabs.map((item) => ({ ...item })), this.activeId);
    this.emitChange();
  }

  persistActive() {
    if (!this.activeId) return;
    const index = this.tabs.findIndex((tab) => tab.id === this.activeId);
    if (index >= 0) this.tabs[index] = this.readDocument(this.tabs[index]);
  }

  currentDocument() {
    this.persistActive();
    const tab = this.tabs.find((item) => item.id === this.activeId);
    return tab ? clone(tab) : null;
  }

  renderDocument(document) {
    const elements = [];
    for (const state of document.states || []) {
      elements.push({
        data: {
          id: state.id,
          label: state.id,
          initial: state.id === document.initial_state,
        },
        position: { x: state.x, y: state.y },
        classes: (document.final_states || []).includes(state.id) ? "final" : "",
      });
    }
    for (const transition of document.transitions || []) {
      elements.push({
        data: {
          id: transition.id || `edge-${++this.edgeCounter}`,
          source: transition.source,
          target: transition.target,
          symbols: [...transition.symbols],
          label: transition.symbols.join(", "),
        },
      });
    }

    this.cy.elements().remove();
    this.cy.add(elements);
    this.updateDecorations();
    if (document.states?.length) this.cy.fit(this.realNodes(), 90);
    this.setTool("select");
  }

  readDocument(tab) {
    const states = this.realNodes().map((node) => ({
      id: node.id(),
      x: node.position("x"),
      y: node.position("y"),
    }));
    const transitions = this.realEdges().map((edge) => ({
      source: edge.data("source"),
      target: edge.data("target"),
      symbols: [...edge.data("symbols")],
    }));
    const symbols = new Set(tab.input_symbols || []);
    for (const transition of transitions) {
      if (tab.type !== "GNFA") {
        for (const symbol of transition.symbols) {
          if (symbol !== "ε") symbols.add(symbol);
        }
      }
    }
    const document = {
      ...tab,
      states,
      initial_state:
        this.realNodes().find((node) => node.data("initial"))?.id() || null,
      final_states: this.realNodes()
        .filter((node) => node.hasClass("final"))
        .map((node) => node.id()),
      transitions,
    };
    if (tab.type !== "GNFA") document.input_symbols = [...symbols].sort();
    else delete document.input_symbols;
    return document;
  }

  realNodes() {
    return this.cy.nodes().filter((node) => !isDecoration(node));
  }

  realEdges() {
    return this.cy.edges().filter((edge) => !isDecoration(edge));
  }

  stateDetails(node) {
    return {
      id: node.id(),
      initial: Boolean(node.data("initial")),
      final: node.hasClass("final"),
    };
  }

  addState(position) {
    const ids = new Set(this.realNodes().map((node) => node.id()));
    let number = 0;
    while (ids.has(`q${number}`)) number += 1;
    const id = `q${number}`;
    const first = this.realNodes().length === 0;
    const document = this.currentDocument();
    const makeFinal =
      document.type === "GNFA" &&
      !first &&
      document.final_states.length === 0;
    this.recordUndo();
    this.cy.add({
      data: { id, label: id, initial: first },
      position,
      classes: makeFinal ? "final" : "",
    });
    this.updateDecorations();
    this.emitChange();
    this.onMessage(`${id} ajouté.`, "success");
  }

  setTool(tool) {
    this.tool = tool;
    this.pendingSource = null;
    this.realNodes().removeClass("transition-source");
    this.cy.container().classList.toggle("tool-state", tool === "state");
    this.cy.container().classList.toggle("tool-transition", tool === "transition");
  }

  selectTransitionEndpoint(id) {
    if (!this.pendingSource) {
      this.pendingSource = id;
      this.cy.getElementById(id).addClass("transition-source");
      this.onMessage("Choisissez l'état d'arrivée.", "info");
      return;
    }
    const source = this.pendingSource;
    this.cancelPendingTransition();
    this.onEdit({ kind: "new-transition", source, target: id });
  }

  cancelPendingTransition() {
    this.pendingSource = null;
    this.realNodes().removeClass("transition-source");
  }

  parseLabels(raw) {
    const document = this.currentDocument();
    const labels =
      document.type === "GNFA"
        ? [String(raw).trim()]
        : String(raw).split(",").map((symbol) => symbol.trim());
    if (!labels.length || labels.some((symbol) => !symbol)) {
      throw new Error("Saisissez au moins une étiquette.");
    }
    if (document.type === "GNFA") {
      return labels;
    }
    for (const symbol of labels) {
      if ([...symbol].length !== 1 && symbol !== "ε") {
        throw new Error("Chaque symbole doit être un caractère.");
      }
      if (document.type === "DFA" && symbol === "ε") {
        throw new Error("Un DFA ne peut pas avoir de transition ε.");
      }
    }
    return [...new Set(labels)];
  }

  checkDeterminism(source, target, symbols, excludedEdgeId = null) {
    if (this.currentDocument().type !== "DFA") return;
    for (const edge of this.realEdges()) {
      if (
        edge.id() === excludedEdgeId ||
        edge.data("source") !== source ||
        edge.data("target") === target
      ) {
        continue;
      }
      const conflict = symbols.find((symbol) =>
        edge.data("symbols").includes(symbol),
      );
      if (conflict) {
        throw new Error(
          `Le DFA a déjà une transition « ${conflict} » depuis ${source}.`,
        );
      }
    }
  }

  addTransition(source, target, rawLabels) {
    const symbols = this.parseLabels(rawLabels);
    this.checkDeterminism(source, target, symbols);
    this.recordUndo();
    let edge = this.realEdges().find(
      (item) =>
        item.data("source") === source && item.data("target") === target,
    );
    if (edge) {
      symbols.forEach((symbol) => {
        if (!edge.data("symbols").includes(symbol)) edge.data("symbols").push(symbol);
      });
      edge.data("label", edge.data("symbols").join(", "));
    } else {
      const reverse = this.realEdges().some(
        (item) =>
          item.data("source") === target && item.data("target") === source,
      );
      edge = this.cy.add({
        data: {
          id: `edge-${++this.edgeCounter}`,
          source,
          target,
          symbols,
          label: symbols.join(", "),
        },
        classes: reverse ? "reverse-edge" : "forward-edge",
      });
    }
    this.emitChange();
    return edge.id();
  }

  updateTransition(edgeId, rawLabels) {
    const edge = this.cy.getElementById(edgeId);
    if (!edge.length) throw new Error("Cette transition n'existe plus.");
    const symbols = this.parseLabels(rawLabels);
    this.checkDeterminism(
      edge.data("source"),
      edge.data("target"),
      symbols,
      edgeId,
    );
    this.recordUndo();
    edge.data("symbols", symbols);
    edge.data("label", symbols.join(", "));
    this.emitChange();
  }

  updateState(id, { name, initial, final }) {
    const node = this.cy.getElementById(id);
    if (!node.length) throw new Error("Cet état n'existe plus.");
    const nextName = name.trim();
    if (!nextName) throw new Error("Le nom d'un état ne peut pas être vide.");
    if (nextName.startsWith("__ui_")) {
      throw new Error("Ce préfixe de nom est réservé à l'interface.");
    }
    if (this.realNodes().some((item) => item.id() !== id && item.id() === nextName)) {
      throw new Error(`L'état « ${nextName} » existe déjà.`);
    }

    const document = this.currentDocument();
    const nextInitial = initial ? id : document.initial_state === id ? null : document.initial_state;
    const nextFinals = new Set(document.final_states);
    if (final) {
      if (document.type === "GNFA") nextFinals.clear();
      nextFinals.add(id);
    } else {
      nextFinals.delete(id);
    }
    if (document.type === "GNFA") {
      if (nextFinals.size > 1) throw new Error("Un GNFA ne peut avoir qu'un état final.");
      if (nextInitial && nextFinals.has(nextInitial)) {
        throw new Error("L'état initial et l'état final d'un GNFA doivent être distincts.");
      }
      if (!nextFinals.size && document.final_states.includes(id)) {
        throw new Error("Un GNFA doit conserver un état final.");
      }
    }

    this.recordUndo();
    const updated = {
      ...document,
      states: document.states.map((state) => ({
        ...state,
        id: state.id === id ? nextName : state.id,
      })),
      initial_state: nextInitial === id ? nextName : nextInitial,
      final_states: [...nextFinals].map((state) =>
        state === id ? nextName : state,
      ),
      transitions: document.transitions.map((transition) => ({
        ...transition,
        source: transition.source === id ? nextName : transition.source,
        target: transition.target === id ? nextName : transition.target,
      })),
    };
    const index = this.tabs.findIndex((tab) => tab.id === this.activeId);
    this.tabs[index] = updated;
    this.renderDocument(updated);
    this.emitChange();
  }

  setType(type) {
    if (!TYPES.has(type)) throw new Error("Type d'automate inconnu.");
    const document = this.currentDocument();
    if (document.type === type) return;
    this.recordUndo();
    const tab = this.tabs.find((item) => item.id === this.activeId);
    tab.type = type;
    if (type === "GNFA") {
      const initial = document.initial_state;
      const final = document.final_states.find((id) => id !== initial);
      this.realNodes().forEach((node) => {
        node.toggleClass("final", node.id() === final);
      });
      if (!final && this.realNodes().length > 1) {
        const candidate = this.realNodes().find((node) => node.id() !== initial);
        candidate?.addClass("final");
      }
    }
    this.emitChange();
  }

  updateDecorations() {
    this.cy.elements(".ui-decoration").remove();
    const initial = this.realNodes().find((node) => node.data("initial"));
    if (initial) {
      const markerId = "__ui_initial";
      this.cy.add({
        data: { id: markerId },
        position: {
          x: initial.position("x") - 55,
          y: initial.position("y"),
        },
        classes: "ui-decoration initial-marker",
        selectable: false,
        grabbable: false,
      });
      this.cy.add({
        data: {
          id: "__ui_initial_edge",
          source: markerId,
          target: initial.id(),
        },
        classes: "ui-decoration initial-edge",
        selectable: false,
        grabbable: false,
      });
    }
    this.realNodes()
      .filter((node) => node.hasClass("final"))
      .forEach((node) => {
        this.cy.add({
          data: { id: `__ui_final_${encodeURIComponent(node.id())}` },
          position: node.position(),
          classes: "ui-decoration final-ring",
          selectable: false,
          grabbable: false,
        });
      });
  }

  syncDecorations(node) {
    const initialMarker = this.cy.getElementById("__ui_initial");
    if (node.data("initial") && initialMarker.length) {
      initialMarker.position({
        x: node.position("x") - 55,
        y: node.position("y"),
      });
    }
    const ring = this.cy.getElementById(
      `__ui_final_${encodeURIComponent(node.id())}`,
    );
    if (ring.length) ring.position(node.position());
  }

  setHighlights(stateIds, edgeIds = []) {
    this.clearHighlights();
    const active = new Set(stateIds);
    this.realNodes().forEach((node) => {
      if (active.has(node.id())) node.addClass("active-state");
    });
    edgeIds.forEach((id) => this.cy.getElementById(id).addClass("active-transition"));
  }

  clearHighlights() {
    this.realNodes().removeClass("active-state");
    this.realEdges().removeClass("active-transition");
  }

  findTransitionIds(sources, targets, symbol) {
    const sourceSet = new Set(sources);
    const targetSet = new Set(targets);
    return this.realEdges()
      .filter(
        (edge) =>
          sourceSet.has(edge.data("source")) &&
          targetSet.has(edge.data("target")) &&
          edge.data("symbols").some((label) => label === symbol || label === "ε"),
      )
      .map((edge) => edge.id());
  }

  deleteElement(element) {
    this.recordUndo();
    element.remove();
    this.updateDecorations();
    this.emitChange();
    this.onMessage("Élément supprimé.", "info");
  }

  deleteSelection() {
    const selected = this.cy.$(":selected").filter((element) => !isDecoration(element));
    if (!selected.length) return;
    this.recordUndo();
    selected.remove();
    this.updateDecorations();
    this.emitChange();
  }

  recordUndo() {
    const document = this.currentDocument();
    if (!document) return;
    this.undoStack.push(document);
    if (this.undoStack.length > 100) this.undoStack.shift();
    this.redoStack = [];
  }

  restoreDocument(document) {
    const index = this.tabs.findIndex((item) => item.id === document.id);
    if (index >= 0) this.tabs[index] = clone(document);
    this.renderDocument(document);
    this.emitChange();
  }

  undo() {
    if (!this.undoStack.length) return;
    this.redoStack.push(this.currentDocument());
    this.restoreDocument(this.undoStack.pop());
  }

  redo() {
    if (!this.redoStack.length) return;
    this.undoStack.push(this.currentDocument());
    this.restoreDocument(this.redoStack.pop());
  }

  emitChange() {
    this.persistActive();
    this.onChange(this.currentDocument());
    this.onDocumentsChange(this.tabs.map((item) => ({ ...item })), this.activeId);
  }
}
