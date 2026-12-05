const state = (id, x, y) => ({ id, x, y });
const edge = (source, target, ...symbols) => ({ source, target, symbols });

export const examples = [
  {
    title: "DFA — étoile de a",
    description: "Accepte zéro ou plusieurs a.",
    document: {
      type: "DFA",
      states: [state("q0", 0, 0)],
      initial_state: "q0",
      final_states: ["q0"],
      transitions: [edge("q0", "q0", "a")],
    },
  },
  {
    title: "DFA — finit par ab",
    description: "Accepte les mots qui se terminent par ab.",
    document: {
      type: "DFA",
      states: [state("q0", 0, 0), state("q1", 150, -70), state("q2", 300, 0)],
      initial_state: "q0",
      final_states: ["q2"],
      transitions: [
        edge("q0", "q1", "a"),
        edge("q0", "q0", "b"),
        edge("q1", "q1", "a"),
        edge("q1", "q2", "b"),
        edge("q2", "q1", "a"),
        edge("q2", "q0", "b"),
      ],
    },
  },
  {
    title: "NFA — a étoile puis b",
    description: "Accepte a*b avec une boucle sur le premier état.",
    document: {
      type: "NFA",
      states: [state("q0", 0, 0), state("q1", 190, 0)],
      initial_state: "q0",
      final_states: ["q1"],
      transitions: [edge("q0", "q0", "a"), edge("q0", "q1", "b")],
    },
  },
  {
    title: "NFA — transition epsilon",
    description: "Illustre une transition ε avant la lecture de a.",
    document: {
      type: "NFA",
      states: [state("q0", 0, 0), state("q1", 160, 0)],
      initial_state: "q0",
      final_states: ["q1"],
      transitions: [edge("q0", "q1", "ε"), edge("q1", "q1", "a")],
    },
  },
  {
    title: "GNFA — le mot a",
    description: "Une expression régulière sur l'unique arête.",
    document: {
      type: "GNFA",
      states: [state("s", 0, 0), state("f", 180, 0)],
      initial_state: "s",
      final_states: ["f"],
      transitions: [edge("s", "f", "a")],
    },
  },
  {
    title: "GNFA — étoile de a ou b",
    description: "Expression régulière (a|b)* entre les deux états.",
    document: {
      type: "GNFA",
      states: [state("s", 0, 0), state("f", 180, 0)],
      initial_state: "s",
      final_states: ["f"],
      transitions: [edge("s", "f", "(a|b)*")],
    },
  },
];
