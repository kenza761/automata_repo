# Script vidéo — Automata Extensions

Durée cible : **10 minutes**. Capturer l'écran complet, agrandir le terminal
pour rendre les sorties lisibles et garder l'application locale dans le
navigateur. Ne pas annoncer comme livrées les entrées marquées « non
implémenté » dans `STATUS.md`.

| Temps | Commande / action | Ce qui s'affiche | Phrase à dire |
|---|---|---|---|
| 0:00–0:35 | Écran titre : `Automata Extensions — NOM_Prenom`; ouvrir le dépôt et `README.md`. | Présentation du dépôt, dossier `automata_extensions/`, README. | « Bonjour, je présente Automata Extensions, une extension pédagogique d'automata-lib 9.2.0. Le code original est conservé séparément et mes transformations retournent de nouveaux automates. » |
| 0:35–1:10 | Montrer `NOTICE`, `LICENSE`, puis l'arborescence. | Attribution amont, licence et organisation en mixins. | « La bibliothèque amont reste inchangée. Nos ajouts sont organisés autour des automates DFA, NFA et GNFA et de mixins sans état. » |
| 1:10–1:40 | Dans le terminal, lancer `python -m pip install -e .` puis `python -c "import automata; print(automata.__file__)"`. | Installation éditable et chemin vers le paquet local `automata`. | « L'installation est locale et l'import automata pointe vers la copie du projet. » |
| 1:40–2:00 | Lancer `python -m pytest` puis `python -m ruff check automata_extensions tests app`. | Résumé des tests et lint, si les commandes finissent sans erreur. | « Les tests et le lint vérifient le code du projet, en excluant la bibliothèque vendue. » |
| 2:00–2:20 | Ouvrir le terminal et exécuter `python demo.py`. | Début de la démo : DFA pair de `a`, NFA epsilon, traces, regex GNFA. | « Cette commande joue la démonstration de bout en bout : reconnaissance, parcours, relations, minimisation, conversions et grammaire. » |
| 2:20–3:05 | Faire défiler les sections « Analyse et structure », « Complétude, opérations et relations ». | DFS/BFS, états utiles, cycles, complétion, opérations, inclusion et contre-exemple `''`. | « Les méthodes d'analyse couvrent le graphe et le langage. La comparaison donne ici le mot vide comme plus court témoin de différence. Les services de l'éditeur alignent les alphabets sur leur union. » |
| 3:05–3:45 | Montrer « Minimisation et automates résiduels » puis « Conversions NFA ». | Classes de Myhill-Nerode, minimisation, fermeture epsilon, déterminisation et quotients. | « La déterminisation tient compte des transitions epsilon. La minimisation et les conversions sont comparées à des oracles et à des mots énumérés. » |
| 3:45–4:20 | Montrer « Expressions régulières » et « Grammaire régulière ». | `a*b` pour Thompson, Arden et élimination; grammaire avec 3 productions; arbre de dérivation. | « L'exemple `a*b` passe entre regex, automates et grammaire. Les transformations conservent le langage sur les tests différentiels. » |
| 4:20–4:45 | Montrer « Visualisation et échanges de données »; ouvrir `docs/img/dfa_even_a.png` et `docs/img/nfa_a_star_b.png`. | Signature SVG/PNG/PDF/TikZ, aller-retour JSON et diagrammes exportés. | « Les différents exports s'appuient sur une représentation Graphviz commune. Les images du README ont été générées par l'API du projet. » |
| 4:45–5:00 | Montrer la fin de `demo.py`, puis lancer `python -m uvicorn app.server:app --reload`; ouvrir `http://127.0.0.1:8000/`. | Éditeur visuel FastAPI dans le navigateur. | « L'éditeur visuel local partage les services validés et ne dépend d'aucun CDN. » |
| 5:00–5:45 | Cliquer **État** et créer trois états; ajouter les transitions `a` et `b`, puis marquer l'état final par double-clic. | DFA dessiné, validation en direct, aide de démarrage. | « Le canevas permet de dessiner directement un automate; l'état initial et les transitions sont visibles immédiatement. » |
| 5:45–6:35 | Saisir `a` dans la barre supérieure et exécuter. Ouvrir **Tout le reste**, chercher **Minimiser**, exécuter puis ouvrir le résultat dans un nouvel onglet. | Acceptation du mot, comparaison des images avant/résultat et DFA minimal. | « On teste un mot, puis on minimise le DFA depuis la palette et on ouvre le nouvel automate. » |
| 6:35–7:25 | Parcourir les familles de la palette et exécuter une analyse puis une opération binaire avec deux onglets. | Explication, texte et images; résultat lisible. | « La palette expose les opérations validées compatibles avec le type actif. La comparaison utilise les deux onglets sélectionnés. » |
| 7:25–8:10 | Ouvrir les panneaux **Comparer**, **Regex** et **Grammaires**; tester une conversion et un arbre de dérivation. | Comparaison, NFA/DFA issu d'une regex et arbre SVG. | « Les conversions regex et grammaire sont intégrées au même panneau d'outils. » |
| 8:10–8:35 | Exporter en SVG, PNG, TikZ et JSON; importer un JSON sauvegardé. | Fichiers proposés au téléchargement et automate rechargé. | « Les exports et échanges JSON permettent de reprendre le travail dans l'éditeur. » |
| 8:35–9:15 | Revenir à `STATUS.md`, montrer les lignes « Non implémenté » et l'audit final. | Tableau méthode/statut/tests/oracle et limites. | « Je préfère une API plus restreinte et fiable. Les systèmes rationnels généraux, les morphismes et le monoïde syntaxique restent explicitement non implémentés. » |
| 9:15–9:40 | Montrer le README, la documentation Pandoc et la checklist de rendu. | Liens vers l'installation, complexités, exemples et validation de publication. | « Le README, la documentation technique et cette checklist facilitent l'installation, la vérification et la remise du projet. » |
| 9:40–10:00 | Écran final : nom, lien public du dépôt, mention « pas conçue pour les enfants ». | Carton final et URL du dépôt. | « Le dépôt public est indiqué à l'écran. Cette vidéo n'est pas conçue pour les enfants. Merci d'avoir suivi la présentation. » |

## Préparation de la capture

1. Installer les dépendances du projet et Graphviz.
2. À la racine, confirmer `python demo.py` et `python -m uvicorn app.server:app --reload`.
3. Vérifier la lisibilité du navigateur, du terminal et des titres.
4. Remplacer `NOM_Prenom` et l'URL de dépôt par les valeurs réelles avant
   l'enregistrement; ne pas publier de secrets ni de chemins privés.
5. Pour une présentation courte, réduire le temps passé dans le terminal, mais
   ne pas supprimer la démonstration du site ni la mention des limites.
