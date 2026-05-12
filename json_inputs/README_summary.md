# summary.json — Format et maintenance

## Structure

Liste JSON d'objets `{key, texte}` :

```json
[
  { "key": "KI0001", "texte": "Description de l'événement" },
  { "key": "KR0101", "texte": "Description du résultat" }
]
```

## Champs

| Champ  | Type   | Description                                      |
|--------|--------|--------------------------------------------------|
| `key`  | string | Identifiant KI ou KR (ex : `KI0001`, `KR0101`)  |
| `texte`| string | Description textuelle de l'événement ou résultat |

## Maintenance

Ce fichier est **maintenu manuellement**. Il n'est pas généré automatiquement.

Ajouter une entrée pour chaque clé KI/KR présente dans le fichier `.dat`.
Les clés sans entrée dans ce fichier auront `"texte": ""` dans les sorties.
