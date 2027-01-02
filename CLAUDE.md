# Règles de travail

Deux comptes Claude Code travaillent sur ce projet sans partager leurs conversations. Tout ce que l'autre doit savoir est écrit dans le dépôt, d'abord dans `PASSATION.md`.

- **Au début d'une session** : lis `PASSATION.md`, regarde `git status` et les derniers commits, puis résume où on en est avant de modifier quoi que ce soit.
- **Avant de commencer une tâche** : note-la comme « en cours » dans `PASSATION.md`, avec la branche utilisée, puis committe et pousse : sinon l'autre compte ne le voit pas. Ne touche pas à une tâche déjà en cours ailleurs.
- **À la fin d'une tâche, ou quand le responsable du projet dit « passation »** : teste, mets à jour `PASSATION.md` (fait, reste à faire, problèmes ouverts), puis committe et pousse. Dis clairement ce qui n'est pas testé ou pas fini.
- **Commits** : au nom du responsable, `Anelthana`, avec son adresse « noreply » de GitHub (celle des commits existants : `git log -1 --format='%an <%ae>'`), comme auteur et comme committer. Pas de ligne « Co-Authored-By » ni « Claude-Session », ni de mention équivalente dans les demandes de fusion. Cela ne change rien aux textes qui disent qu'un contrôle a été fait par une IA : ils restent.
