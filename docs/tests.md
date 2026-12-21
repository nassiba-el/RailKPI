# Tests unitaires du module Membre 2

## 1. Exécution

Installer `pytest` si nécessaire, puis lancer depuis la racine du projet :

```bash
python -m pytest -v
```

Pour lancer un fichier de tests précis :

```bash
python -m pytest tests/test_lexer.py -v
python -m pytest tests/test_parser.py -v
python -m pytest tests/test_ast.py -v
python -m pytest tests/test_sql_generator.py -v
```

Aucun serveur PostgreSQL n'est requis : les tests de génération SQL utilisent des fixtures et un `ValidatedProgram` fictif.

## 2. Couverture des tests

### `tests/test_lexer.py`
- Mots-clés et fonctions insensibles à la casse.
- Identifiants préservant la casse.
- Nombres entiers et décimaux, formats invalides (`12.`, `12.34.56`, `12abc`).
- Chaînes de caractères et échappements.
- Opérateurs simples et multi-caractères (`<=`, `>=`, `<>` reconnus avant `<`, `>`, `=`).
- Ponctuation `( ) , ;`.
- Commentaires simples `--` et multilignes `/* ... */` avec maintien exact des lignes/colonnes.
- Fins de ligne Windows (`\r\n`).
- Présence systématique du token `EOF`.
- Erreurs lexicales (`@`, chaîne non terminée, commentaire non fermé).

### `tests/test_parser.py`
- Requête simple et requêtes multiples séparées par `;`.
- Définition de plusieurs KPI et de toutes les fonctions (`MOYENNE`, `SOMME`, `COMPTER`, `MIN`, `MAX`, `TAUX`, `RAPPORT`).
- Clause `VIA` avec `DEPART`, `ARRIVEE` et combinaisons multiples.
- Clauses `FILTRER`, `GROUPER_PAR`, `TRIER_PAR` (avec `ASC` par défaut et `DESC`).
- Priorité `ET` sur `OU`, modification par parenthèses, opérateur `NON`, priorité arithmétique (`*`, `/` avant `+`, `-`).
- Erreurs syntaxiques : absence de `DEPUIS`, KPI sans nom, parenthèse fermante manquante, virgule manquante, arguments manquants ou superflus, opérateur incomplet, direction de tri invalide, clause hors ordre, script vide.

### `tests/test_ast.py`
- Construction et égalité des dataclasses AST.
- Rendu textuel lisible via `program.pretty()` et `format_ast()`.

### `tests/test_sql_generator.py`
- `SELECT` simple et agrégations (`AVG`, `SUM`, `COUNT(*)`, `MIN`, `MAX`).
- `TAUX` (pourcentage `FILTER (WHERE ...)`) avec paramètre.
- `RAPPORT` (division décimale sécurisée avec `NULLIF`).
- Requête de référence complète (`GROUPER_PAR mois` calculé, `ORDER BY`, ordre des paramètres `SELECT` avant `WHERE`).
- Jointures validées `gd` (départ) et `ga` (arrivée), combinaison dans une unique clause `WHERE`.
- Erreur explicite si jointure absente pour une gare `VIA`.
- Protection contre l'injection SQL par les valeurs (`%s`).
- Parenthésage des expressions booléennes imbriquées et combinaison `VIA` + `OU`.
- Traduction idiomatique `<> NULL` → `IS NOT NULL`.
- Rejet des colonnes non validées et des AST non marqués comme validés.
- Génération multi-requêtes via `generate_all()`.
