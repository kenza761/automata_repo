# Checklist de rendu et publication

## Projet

- [ ] `python -m pip install -e ".[app,test]"` fonctionne dans un environnement propre.
- [ ] Graphviz est installé et `dot` est accessible depuis le `PATH`.
- [ ] `python -m pytest` passe.
- [ ] `python -m pytest --doctest-modules` passe.
- [ ] `python -m ruff check automata_extensions tests app` passe.
- [ ] `python demo.py` se termine et génère les quatre images dans `docs/img/`.
- [ ] `python -m uvicorn app.server:app --reload` démarre l'éditeur et les
      parcours Playwright sont vérifiés.
- [ ] `STATUS.md` correspond aux résultats réellement exécutés; aucun statut
      « OK » n'est ajouté sans pytest vert.
- [ ] `automata/` est inchangé.
- [ ] Aucun secret, fichier temporaire, environnement virtuel ou donnée
      personnelle n'est inclus dans le dépôt.

## Documentation et licence

- [ ] README avec instructions d'installation et de lancement du site.
- [ ] Images DFA/NFA présentes et lisibles dans `docs/img/`.
- [ ] Complexités et limites décrites sans présenter les sujets non implémentés
      comme livrés.
- [ ] Attribution d'automata-lib conservée dans `NOTICE`.
- [ ] Licence MIT et documentation présentes.
- [ ] Si un PDF est demandé : Pandoc et un moteur PDF installés, puis commande
      exécutée avec succès :
      `pandoc docs/documentation.md --pdf-engine=xelatex -o docs/documentation.pdf`.

## Vidéo publique

- [ ] Titre public exact : `NOM_Prenom`.
- [ ] La vidéo présente le terminal, les familles d'algorithmes, la comparaison,
      la simulation pas à pas et l'éditeur visuel FastAPI.
- [ ] La description ou les paramètres de publication indiquent **« pas conçue
      pour les enfants »**.
- [ ] Aucun secret, jeton, courriel privé ou chemin personnel n'est visible.
- [ ] Sous-titres ou narration compréhensibles; sorties terminal lisibles.
- [ ] L'URL publique de la vidéo est testée après publication.

## Dépôt et annonce

- [ ] Dépôt GitHub rendu **public**.
- [ ] README s'affiche correctement sur GitHub; liens et images fonctionnent.
- [ ] Commentaire épinglé contenant le lien du dépôt public.
- [ ] Vérifier vidéo et dépôt en navigation privée, déconnecté de son compte.
- [ ] Confirmer que le lien du commentaire épinglé ouvre bien le dépôt attendu.
