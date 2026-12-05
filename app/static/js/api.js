async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Impossible de joindre le serveur. Vérifiez votre connexion.");
  }

  if (!response.ok) {
    let message = `La requête a échoué (${response.status}).`;
    try {
      const payload = await response.json();
      if (typeof payload.error === "string") message = payload.error;
    } catch {
      // Ne jamais afficher le corps brut d'une réponse inattendue.
    }
    throw new Error(message);
  }
  return response;
}

function jsonOptions(body) {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export async function validateAutomaton(automaton) {
  const response = await request("/api/validate", jsonOptions({ automaton }));
  return response.json();
}

export async function executeOperation(automaton, operation, parameters, other) {
  const response = await request(
    "/api/execute",
    jsonOptions({ automaton, operation, parameters, other }),
  );
  return response.json();
}

export async function compareAutomata(automaton, other) {
  const response = await request(
    "/api/compare",
    jsonOptions({ automaton, other }),
  );
  return response.json();
}

export async function renderAutomaton(automaton, highlightedStates = []) {
  const response = await request(
    "/api/render",
    jsonOptions({ automaton, highlighted_states: highlightedStates }),
  );
  const result = await response.json();
  return result.svg;
}

export async function simulateWord(automaton, word) {
  const response = await request(
    "/api/simulate",
    jsonOptions({ automaton, word }),
  );
  return response.json();
}

export async function exportAutomaton(automaton, format) {
  const response = await request(
    "/api/export",
    jsonOptions({ automaton, format }),
  );
  if (format === "json") {
    const document = await response.json();
    return new Blob([`${JSON.stringify(document, null, 2)}\n`], {
      type: "application/json",
    });
  }
  return response.blob();
}

export async function catalog() {
  const response = await request("/api/catalog");
  return response.json();
}
