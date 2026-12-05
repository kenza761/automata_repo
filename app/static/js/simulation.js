import { simulateWord } from "./api.js";

function statesIn(configuration) {
  if (typeof configuration === "string") return [configuration];
  if (!Array.isArray(configuration)) return [];
  return configuration.flat(Infinity).filter((state) => typeof state === "string");
}

export class SimulationController {
  constructor(editor, { onUpdate, onMessage }) {
    this.editor = editor;
    this.onUpdate = onUpdate;
    this.onMessage = onMessage;
    this.result = null;
    this.word = "";
    this.step = 0;
  }

  async prepare(word) {
    const document = this.editor.currentDocument();
    this.result = await simulateWord(document, word);
    this.word = word;
    this.step = 0;
    this.renderStep();
    return this.result;
  }

  async run(word) {
    const result = await this.prepare(word);
    this.step = Array.from(word).length;
    this.renderStep();
    return result;
  }

  async start(word) {
    const result = await this.prepare(word);
    this.onMessage(
      Array.from(word).length === 0
        ? result.accepted
          ? "Le mot vide est accepté."
          : "Le mot vide est refusé."
        : "Simulation pas à pas prête.",
      "info",
    );
    return result;
  }

  advance() {
    if (!this.result || this.step >= Array.from(this.word).length) return;
    this.step += 1;
    this.renderStep();
  }

  reset() {
    this.result = null;
    this.word = "";
    this.step = 0;
    this.editor.clearHighlights();
    this.onUpdate({ step: 0, total: 0, status: "Prêt", outcome: "" });
  }

  renderStep() {
    if (!this.result) return;
    const characters = Array.from(this.word);
    const configurations = this.result.configurations;
    const current = configurations[this.step];
    const activeStates = statesIn(current);
    let activeTransitions = [];
    if (this.step > 0) {
      const previousStates = statesIn(configurations[this.step - 1]);
      activeTransitions = this.editor.findTransitionIds(
        previousStates,
        activeStates,
        characters[this.step - 1],
      );
    }
    this.editor.setHighlights(activeStates, activeTransitions);

    const complete = this.step === characters.length;
    const status = complete
      ? this.result.accepted
        ? "Accepté"
        : "Refusé"
      : this.step === 0
        ? "Pas à pas"
        : "En cours";
    this.onUpdate({
      step: this.step,
      total: characters.length,
      status,
      outcome: complete ? (this.result.accepted ? "accepted" : "rejected") : "running",
    });
  }
}
