# Automata Extensions

Projet pédagogique de L2 : extensions validées pour **automata-lib 9.2.0**.
Le paquet amont est conservé sans modification dans `automata/`; tout le code
ajouté se trouve dans `automata_extensions/`.

Le projet privilégie la correction aux fonctionnalités spéculatives. Les
méthodes exposées comme validées sont inventoriées dans [STATUS.md](./STATUS.md).
Les morphismes d'automates, le solveur générique de systèmes rationnels et le
monoïde syntaxique ne sont pas implémentés.

## Installation

Python 3.10 ou plus récent est requis. Graphviz doit être installé séparément,
avec l'exécutable `dot` accessible dans le `PATH` (sous Windows, redémarrer le
terminal après l'installation).

```shell
python -m pip install -e ".[app,test]"
python -m playwright install chromium
python -m pytest --cov=automata_extensions --cov=app --cov-report=term-missing
python -m pytest --doctest-modules
python -m ruff check automata_extensions tests app
```

Le test d'import confirme que `import automata` charge la copie locale,
plutôt qu'un paquet installé différent.

## Lancer l'application

Depuis la racine du dépôt :

```shell
python -m pip install -e ".[app]"
uvicorn app.server:app --reload
```

L'éditeur visuel est disponible sur `http://127.0.0.1:8000/`. Cytoscape.js et
ses assets sont servis localement (aucune dépendance CDN); l'API interactive
est sur `/docs`. Les routes `/api/catalog`, `/api/validate`,
`/api/execute`, `/api/simulate`, `/api/compare`, `/api/render`, `/api/export`
et `/api/grammar` exposent les services testés avec un document d'automate
éditeur : identifiants d'états et positions `x`/`y`, état initial, états finaux
et transitions sous forme d'arêtes `{source, target, symbols}`. Le symbole
`ε` représente une transition epsilon NFA. Les opérations sont limitées aux
entrées approuvées dans `STATUS.md`.

Dans l'éditeur, `Ctrl+K` ouvre la palette filtrée par famille et type
d'automate. Le panneau latéral exécute les opérations du catalogue, compare les
onglets ouverts, convertit regex et grammaires, affiche les arbres de dérivation
en SVG et permet d'ouvrir les automates produits dans un nouvel onglet.
Les opérations binaires et la comparaison étendent les deux alphabets à leur
union; un symbole sans transition reste rejeté par l'automate correspondant.

Pour créer et tester un automate, choisir **État** puis cliquer sur le canevas,
ajouter des **Transitions**, puis double-cliquer sur un état pour le rendre
final. Saisir un mot dans la barre supérieure et cliquer **Exécuter**. Pour
minimiser le DFA, ouvrir **Tout le reste** ou appuyer sur `Ctrl+K`, chercher
**Minimiser**, puis ouvrir le résultat dans un nouvel onglet.

![Éditeur visuel avec un DFA dessiné et testé](docs/img/editor_canvas.png)

![Résultat de minimisation du DFA dans l'éditeur](docs/img/editor_minimisation.png)

Les tests navigateur sont inclus dans `python -m pytest`. Pour ne rejouer que
ceux-ci pendant le développement :

```shell
python -m pytest tests/test_editor_e2e.py
```

## Vidéo de démonstration (30 minutes ou plus)

Le script Playwright enregistre les onze chapitres dans des fichiers WebM
séparés, dans un navigateur visible en 1920 × 1080. La durée par défaut visée
est de 34 minutes pour les étapes narrées; le script refuse un plan inférieur
à 31 minutes. Les durées réelles des commandes de qualité, exécutées en direct,
s’ajoutent au plan et sont reportées dans le minutage après l’enregistrement.
Les textes exacts des sous-titres, les minutages et les résultats réellement
retournés par l’API sont écrits dans `docs/video/`. Si le PDF manque, le script
le génère depuis `docs/documentation.md` avec Chromium.

Installer les dépendances et Chromium :

```shell
python -m pip install -e ".[app,test,recording]"
python -m playwright install chromium
```

Sous Windows, installer FFmpeg, puis ouvrir un nouveau terminal pour que
l’exécutable soit accessible dans le `PATH` :

```powershell
winget install Gyan.FFmpeg.Shared
ffmpeg -version
```

Enregistrer toute la démonstration, rejouer uniquement le chapitre 6, puis
assembler les onze chapitres :

```shell
python scripts/record_demo.py
python scripts/record_demo.py --cible-minutes 34
python scripts/record_demo.py --chapitre 6
python scripts/record_demo.py --assembler
```

Les vidéos unitaires sont `docs/video/chapitre-01.webm` à
`docs/video/chapitre-11.webm`; l’assemblage produit `docs/video/demo.mp4`.
Une erreur de navigateur, d’API ou de commande arrête l’enregistrement et
conserve une capture de reprise dans `docs/video/reprise/`.

## Exemples et diagrammes

La démonstration complète est exécutable avec :

```shell
python demo.py
```

Elle construit des exemples DFA et NFA, exécute les familles d'algorithmes,
vérifie des conversions et des échanges JSON, et génère les illustrations
ci-dessous via les méthodes publiques `svg()` et `png()`.

Un DFA complet reconnaissant les mots comportant un nombre pair de `a` :

![DFA : nombre pair de a](docs/img/dfa_even_a.png)

Le SVG correspondant : [dfa_even_a.svg](docs/img/dfa_even_a.svg).

Un NFA epsilon reconnaissant `a*b` :

![NFA : a étoile suivi de b](docs/img/nfa_a_star_b.png)

Le SVG correspondant : [nfa_a_star_b.svg](docs/img/nfa_a_star_b.svg).

Les images raster et vectorielles sont enregistrées dans `docs/img/`. Pour les
régénérer :

```shell
python demo.py
```

## API et algorithmes

Les algorithmes qui s'appliquent aux graphes fonctionnent sur DFA, NFA et GNFA
lorsque le sens de la méthode est pertinent. L'acceptation et les traces de
mots concernent les DFA et NFA. La complétude d'un GNFA n'a pas de sens et
produit une erreur explicite. Les méthodes de produit de la bibliothèque
exigent des alphabets identiques; les services de l'éditeur normalisent les
deux entrées vers leur union.

Dans le tableau, `V` est le nombre d'états, `E` le nombre de transitions,
`|Σ|` la taille de l'alphabet, `n` la longueur du mot, et `R` le nombre de
paires d'états effectivement atteintes lors d'une exploration produit.
Les bornes indiquent l'ordre de grandeur algorithmique; elles excluent le
coût d'impression des structures de sortie.

| Famille | Algorithmes publics | Complexité typique |
|---|---|---|
| Parcours et structure | DFS itératif/récursif, BFS, états accessibles/coaccessibles/utiles, prédécesseurs, sous-automate induit | `O(V + E)` |
| Graphe | Composantes fortement connexes (Tarjan), cycles globaux ou depuis un état | `O(V + E)` |
| Langage et élagage | `accepts`, `trace`, `is_empty`, `is_finite`, `trim`, `is_trim` | Parcours `O(V + E)`; simulation DFA `O(n)`, NFA au plus `O(n(V + E))` |
| Complétude | `is_complete`, `complete` | `O(V|Σ| + E)` |
| Opérations | Produit cartésien, union, intersection, différence, complément, renversement | Produit DFA `O(R|Σ|)`; conversion NFA-DFA au pire exponentielle |
| Relations | Inclusion, équivalence, isomorphisme, universalité, contre-exemple | Recherche produit `O(R|Σ|)`; isomorphisme peut être exponentiel |
| Préfixes | Préfixe-clos, plus grand sous-langage préfixe-clos | `O(V|Σ|)` pour un DFA totalisé; conversion d'un NFA au pire exponentielle |
| Minimisation | Paires distinguables, classes de Myhill-Nerode, minimalité, minimisation | Partition DFA `O(V|Σ| log V)`; table de distinguabilité `O(V²|Σ|)` |
| NFA | Fermeture epsilon, élimination epsilon, déterminisation | Fermeture `O(V + Eε)`; déterminisation au pire `O(2^V|Σ|)` |
| Regex | Thompson, dérivées, DFA/NFA vers regex par élimination ou Arden | Automates dérivés jusqu'à exponentiel; élimination d'états au pire exponentielle en taille d'expression |
| Grammaire | DFA/NFA ↔ grammaire régulière, arbres de dérivation | Conversion `O(V + E)`; énumération proportionnelle aux règles et arbres retournés |
| Automate résiduel | Construction du DFA minimal complet | Dominée par déterminisation/minimisation; exponentielle au pire pour un NFA |
| Visualisation | Graphviz, DOT, SVG, PNG, PDF, TikZ | Préparation `O(V log V + E log E)`; le rendu dépend de Graphviz |

### Architecture

`ExtendedFA` combine les mixins d'analyse, de conversion, de grammaire et de
visualisation avec la classe `FA` d'automata-lib. `ExtendedDFA`,
`ExtendedNFA` et `ExtendedGNFA` ajoutent les types spécialisés de la
bibliothèque originale. Les mixins n'ajoutent pas d'état mutable. Les
transformations retournent un nouvel automate et peuvent être composées.

L'ordre concret des bases est ajusté aux contraintes de résolution de méthodes
de Python : les classes automata-lib spécialisées précèdent `ExtendedFA`
(`ExtendedDFA(DFA, ExtendedFA)`, et de même pour NFA/GNFA). Cela conserve les
deux branches d'héritage tout en permettant un MRO valide.

### Types et conversions

- `ExtendedDFA`, `ExtendedNFA` et `ExtendedGNFA` prolongent les automates
  déterministes, non déterministes et généralisés.
- `regex_to_nfa()` et `ExtendedNFA.from_regex()` construisent un NFA par
  Thompson; `nfa_to_dfa()` applique la construction par sous-ensembles.
- `ExtendedDFA.to_regex()` utilise l'élimination d'états et
  `ExtendedDFA.to_regex_arden()` résout les équations d'états avec le lemme
  d'Arden. Les deux renvoient `None` pour le langage vide.
- `regex_to_dfa_by_derivatives()` construit un DFA depuis les dérivées de
  Brzozowski. Les répétitions bornées ne sont pas prises en charge.
- `RegularGrammar`, `Nonterminal` et `DerivationTree` représentent des
  grammaires régulières à productions `A -> aB`, `A -> a` et `A -> epsilon`.

## Tests et validation

`STATUS.md` contient le statut, le nombre de tests et l'oracle des méthodes.
Les transformations sont vérifiées par tests d'immuabilité et par comparaison
à automata-lib, aux langages exhaustifs jusqu'à la longueur six ou à des
automates générés aléatoirement (200 cas pour les algorithmes indiqués).
L'audit documente aussi séparément la validation des services FastAPI,
Graphviz et des parcours Playwright, qui ne sont pas des algorithmes de
reconnaissance de langage.

Validation finale : 639 tests réussis sous couverture, 715 doctests réussis et
Ruff réussi. `automata_extensions` est couvert à 96 % (1 234 instructions) et
`app` à 87 % (641 instructions), soit 93 % de couverture Python globale.
Les lignes manquantes et leur justification sont consignées dans `STATUS.md`.

### Limites

- La couverture pytest mesure le Python (`app` et `automata_extensions`), pas
  les lignes JavaScript/CSS/HTML ni le processus Uvicorn enfant des tests
  Playwright; les routes sont couvertes par TestClient et les interactions par
  Playwright Chromium.
- Les oracles par énumération couvrent les mots jusqu'à la longueur 6. Les
  tests différentiels aléatoires sont limités aux algorithmes et échantillons
  précisés dans `STATUS.md`; ils ne constituent pas une preuve formelle.
- Les symboles d'entrée DFA/NFA sont des caractères uniques, conformément au
  modèle automata-lib utilisé ici. Les étiquettes GNFA sont des expressions
  régulières; le GNFA n'est pas directement simulable comme un DFA/NFA.
- Le rendu SVG/PNG/TikZ requiert Graphviz installé sur la machine. Le serveur
  et l'éditeur n'utilisent aucun CDN, mais Graphviz reste un prérequis système.
- La suite validée passe avec deux avertissements non bloquants : dépréciation
  `audioop` importée par `pydub` et dépréciation de fixture signalée par
  `pytest-playwright`.

Pour rejouer la démonstration des sorties réellement obtenues et générer les
diagrammes :

```shell
python demo.py
```

La documentation détaillée prête pour Pandoc est dans
[docs/documentation.md](./docs/documentation.md). La génération PDF suppose
Pandoc ainsi qu'un moteur PDF tel que XeLaTeX; la présence de ces outils dépend
de la machine.

## Licence et attribution

Le code d'extension est distribué sous licence MIT; voir [LICENSE](./LICENSE).
La bibliothèque originale est distribuée sous sa licence amont et reste
inchangée dans `automata/`. Les auteurs, le dépôt et l'attribution sont
référencés dans [NOTICE](./NOTICE).
