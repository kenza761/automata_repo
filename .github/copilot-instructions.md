# Contrat du projet

1. **Bibliothèque originale.** Le dossier `automata/` à la racine est la
   bibliothèque automata-lib 9.2.0, copiée telle quelle. Il est en lecture
   seule : ne jamais y créer, modifier, renommer, formater (ruff/black/isort)
   ni supprimer un fichier. L'exclure du lint, du formatage et de la
   couverture. Tout notre code va dans `automata_extensions/`. Avant
   d'écrire du code, inspecter ce dossier (classes FA/DFA/NFA/GNFA, signatures
   réelles, méthodes déjà existantes) et ne rien supposer de mémoire. Si une
   méthode existe déjà (minify, complement, union, issubset, to_nfa,
   eliminate_lambda, reverse, to_regex...), écrire un simple wrapper.
   Premier commit séparé : `chore: add automata-lib 9.2.0 (unmodified)`.
2. **Architecture : héritage + mixins.**

   ```text
   automata_extensions/
     __init__.py
     fa/ {__init__, base, dfa, nfa, gnfa}.py
     fa/mixins/ {analyse, conversions, grammaire, visualisation}.py
     pda/, regex/, tm/ (squelettes minimaux)
   tests/ (pytest + conftest.py), pyproject.toml, README.md, LICENSE (MIT à
   mon nom), NOTICE (attribution d'automata-lib : auteurs, lien, licence,
   code non modifié).
   ```

   `ExtendedFA(AnalyseMixin, ConversionMixin, GrammaireMixin,
   VisualisationMixin, FA)` puis `ExtendedDFA(ExtendedFA, DFA)`,
   `ExtendedNFA`, `ExtendedGNFA`. Les mixins n'ont jamais de `__init__` ni
   d'état. Maximum d'algorithmes au niveau `ExtendedFA`.
3. **Immutabilité.** Ne jamais modifier `self` ; toute transformation retourne
   un nouvel automate ; méthodes composables (par exemple
   `a.trim().minimize().to_regex()`).
4. **Style.** Typage complet, `frozenset`, PEP 8, noms classiques
   (`accessible_states`, `trim`, `complete`, `complement`, `is_complete`...),
   algorithmes pédagogiques et lisibles, sans optimisation prématurée.
   Docstring numpy-style sur chaque méthode : résumé, Parameters, Returns,
   Complexity, References, exemple doctest.
5. **Definition of Done.** Une méthode n'est terminée que si :
   a. elle est implémentée et documentée ;
   b. elle a au moins 5 tests pytest (nominal, limite, vide, un état, états
   inaccessibles, états puits, plusieurs composantes) ;
   c. elle est validée contre un oracle : résultat d'automata-lib, ou test par
   force brute (comparer les langages en énumérant tous les mots jusqu'à la
   longueur 6), ou test sur automates aléatoires (200 cas) ;
   d. elle ne modifie pas `self` (test d'immuabilité) ;
   e. `python -m pytest --doctest-modules` passe entièrement.

   Si une méthode ne peut pas être rendue correcte, ne pas la livrer : la
   retirer de l'API publique et la noter « non implémentée » dans `STATUS.md`.
   Interdits : code factice, `pass`, `NotImplementedError` dans l'API exposée,
   sorties inventées dans les docstrings, tests supprimés ou affaiblis pour
   faire passer.
6. **Suivi.** Créer `STATUS.md`, un tableau (n° du sujet | méthode | statut |
   nb de tests | oracle utilisé). « OK » uniquement si pytest est réellement
   vert.
7. **Git.** Un commit par lot cohérent, message clair (`feat: ...`,
   `test: ...`, `docs: ...`). Ne jamais forcer de push.
