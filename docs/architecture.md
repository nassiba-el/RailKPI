# Architecture du module Membre 2 (RailKPI)

## 1. Vue d'ensemble du flux de données

```mermaid
flowchart LR
    A["Script RailKPI (.rk)"] --> B["Lexer (lexer/lexer.py)"]
    B -->|"list[Token]"| C["Parser (parser/parser.py)"]
    C -->|"Program (AST)"| D["Module sémantique (Membre 3)"]
    S["Schema (Membre 1)"] --> D
    D -->|"ValidatedProgram + JoinInfo"| E["SQLGenerator (sql_generator/generator.py)"]
    E -->|"SQLResult(sql, params)"| F["Exécuteur psycopg2 (Membre 1)"]
```

## 2. Séparation des responsabilités

| Module | Fichiers | Rôle |
|--------|----------|------|
| `lexer` | `tokens.py`, `lexer.py` | Découpe le script en tokens typés avec `(line, column)` ; rejette les caractères inconnus, chaînes et commentaires non fermés, et nombres mal formés. |
| `parser` | `ast_nodes.py`, `parser.py` | Parseur descendant récursif produisant un AST typé (`dataclasses`) sans aucune logique SQL ni sémantique. |
| `semantic` | `contracts.py` | Contrats partagés (`JoinInfo`, `StationFilterMapping`, `ValidatedQuery`, `ValidatedProgram`, `SchemaContract`) permettant une intégration propre avec les membres 1 et 3. |
| `sql_generator` | `generator.py` | Traduit un `ValidatedProgram` ou `ValidatedQuery` en SQL PostgreSQL sécurisé avec placeholders `%s` et tuple `params`. |

## 3. Sécurité SQL et prévention des injections

Le générateur SQL applique deux niveaux de protection :

1. **Valeurs utilisateur** : tous les littéraux (chaînes, entiers, décimaux, booléens) sont transmis dans `SQLResult.params` via des marqueurs `%s` compatibles `psycopg2`. Ils ne sont jamais concaténés dans la chaîne SQL.
2. **Identifiants SQL** : comme PostgreSQL ne permet pas de paramétrer les noms de tables, colonnes ou alias avec `%s`, chaque identifiant est vérifié par :
   - une expression régulière stricte `^[A-Za-z_][A-Za-z0-9_]*$`,
   - la liste blanche explicite fournie par le membre 3 (`allowed_columns`, `computed_columns`, `allowed_kpi_names`).

## 4. Gestion des jointures et des gares

Le générateur SQL **ne recherche pas** de chemin de jointure de manière concurrente au membre 3.

Il consomme les objets `JoinInfo` fournis dans `ValidatedQuery.joins` :

- Gare de départ : alias `gd`, condition `gd.nom_gare = %s`.
- Gare d'arrivée : alias `ga`, condition `ga.nom_gare = %s`.

Si une requête contient une clause `VIA DEPART(...)` ou `VIA ARRIVEE(...)` sans jointure validée correspondante, `SQLGenerator` lève explicitement une `SQLGenerationError`.

## 5. Champs dérivés et regroupement temporel

Pour des champs comme `mois` (qui ne sont pas nécessairement des colonnes physiques de `circulation`), `ValidatedQuery.computed_columns` permet au module sémantique de fournir une correspondance explicite :

```python
computed_columns = {
    "mois": "EXTRACT(MONTH FROM c.date_circulation)"
}
```

Le générateur SQL n'invente aucune transformation implicite pour les identifiants inconnus.

## 6. Ordre des clauses et des paramètres

Les clauses sont émises dans l'ordre SQL standard : `SELECT`, `FROM`, `JOIN`, `WHERE`, `GROUP BY`, `ORDER BY`.

Les paramètres sont ajoutés dans une liste au fil de la compilation des clauses, garantissant une correspondance stricte 1-à-1 entre chaque `%s` et sa valeur dans `SQLResult.params` (par exemple, le paramètre d'un `TAUX(...)` dans `SELECT` précède les paramètres de `VIA` et `FILTRER` dans `WHERE`).
