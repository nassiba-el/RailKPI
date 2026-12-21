# RailKPI — Module Membre 2 : Syntaxe et génération SQL

## 1. Présentation de RailKPI

**RailKPI** est un projet universitaire de compilation permettant d'analyser des données ferroviaires à partir d'un mini-langage déclaratif dédié aux indicateurs KPI (`retard_moyen`, `taux_retard`, etc.).

La chaîne globale de compilation du groupe (4 membres) est :

```text
Script RailKPI
   → Lexer (Membre 2)
   → Tokens
   → Parser descendant récursif (Membre 2)
   → AST brut
   → Analyse sémantique + Schéma (Membre 3 + Membre 1)
   → AST validé + jointures
   → Générateur SQL PostgreSQL (Membre 2)
   → SQL + paramètres psycopg2
   → Exécution PostgreSQL (Membre 1)
   → Interface graphique (Membre 4)
```

---

## 2. Objectif du module Membre 2

Ce dépôt implémente exclusivement la responsabilité du **Membre 2** :

- Définition des tokens et analyse lexicale (`lexer/`).
- Définition des nœuds AST et analyse syntaxique par descente récursive (`parser/`).
- Gestion explicite des erreurs lexicales (`LexicalError`) et syntaxiques (`RailKPISyntaxError`) avec ligne et colonne.
- Contrats d'intégration sémantique (`semantic/contracts.py`) permettant de connecter facilement les modules des membres 1 et 3.
- Génération SQL PostgreSQL paramétrée compatible `psycopg2` (`sql_generator/`).

Ce module **ne contient pas** :
- d'interface graphique (Membre 4),
- de base de données PostgreSQL réelle (Membre 1),
- d'analyse sémantique complète (Membre 3).

---

## 3. Architecture des dossiers

```text
RailKPI/
├── lexer/
│   ├── __init__.py
│   ├── tokens.py
│   └── lexer.py
├── parser/
│   ├── __init__.py
│   ├── ast_nodes.py
│   └── parser.py
├── sql_generator/
│   ├── __init__.py
│   └── generator.py
├── semantic/
│   ├── __init__.py
│   └── contracts.py
├── tests/
│   ├── __init__.py
│   ├── test_lexer.py
│   ├── test_parser.py
│   ├── test_ast.py
│   └── test_sql_generator.py
├── examples/
│   ├── exemple1.rk
│   ├── exemple2.rk
│   ├── exemple3.rk
│   ├── exemple4.rk
│   ├── exemple5.rk
│   └── exemple_invalide.rk
├── docs/
│   ├── grammaire.md
│   ├── architecture.md
│   ├── ast.md
│   └── tests.md
├── main.py
├── requirements.txt
├── README.md
└── .gitignore
```

---

## 4. Prérequis et installation

- **Python 3.10+** (aucune dépendance externe pour le lexer, le parser ou le générateur SQL).
- **pytest** pour exécuter la suite de tests unitaires.
- Aucune instance PostgreSQL n'est requise pour utiliser ou tester ce module.

Installation des dépendances de test :

```bash
python -m pip install -r requirements.txt
```

---

## 5. Lancer les tests et la démonstration

### Exécuter tous les tests

```bash
python -m pytest -v
```

### Lancer la démonstration CLI

```bash
# Exécute l'exemple de référence (examples/exemple1.rk)
python main.py

# Exécute un script précis
python main.py examples/exemple3.rk

# Exécute tous les fichiers du dossier examples/
python main.py --all-examples

# Saisie interactive dans le terminal
python main.py --interactive
```

---

## 6. Utilisation programmatique

```python
from lexer.lexer import Lexer
from parser.parser import Parser
from sql_generator.generator import SQLGenerator

script = """
ANALYSER
    KPI retard_moyen = MOYENNE(retard_minutes)
DEPUIS circulation
FILTRER retard_minutes > 10;
"""

tokens = Lexer(script).tokenize()
ast = Parser(tokens).parse()
print(ast.pretty())
```

Pour générer du SQL à partir d'un AST validé fourni par le membre 3 :

```python
sql_result = SQLGenerator().generate(validated_ast)
print(sql_result.sql)
print(sql_result.params)
```

---

## 7. Exemples de scripts RailKPI

### Référence (`examples/exemple1.rk`)

```text
ANALYSER
    KPI retard_moyen = MOYENNE(retard_minutes),
    KPI taux_retard = TAUX(retard_minutes > 5)
DEPUIS circulation
FILTRER date_circulation >= "2026-01-01"
GROUPER_PAR mois
TRIER_PAR retard_moyen DESC;
```

### Rôles des gares (`examples/exemple3.rk`)

```text
ANALYSER
    KPI total_trains = COMPTER(),
    KPI retard_max = MAX(retard_minutes)
DEPUIS circulation
VIA DEPART("Rabat") ET ARRIVEE("Casa Voyageurs")
FILTRER annule = FAUX
TRIER_PAR retard_max DESC;
```

---

## 8. Résumé des composants

- **Lexer** (`lexer/lexer.py`, `lexer/tokens.py`) : reconnaît les mots-clés (insensible à la casse), fonctions, identifiants (casse préservée), nombres entiers/décimaux, chaînes avec échappement, opérateurs multi-caractères (`<=`, `>=`, `<>`) avant les opérateurs simples, ponctuation, commentaires `--` et `/* ... */`, et termine par `EOF`.
- **AST** (`parser/ast_nodes.py`) : dataclasses immuables (`Program`, `Query`, `KPI`, `StationFilter`, `OrderBy`, `Literal`, `Identifier`, `UnaryOp`, `BinaryOp`, `FunctionCall`) indépendantes du SQL, plus `format_ast()`.
- **Parser** (`parser/parser.py`) : parseur descendant récursif strictement aligné sur la grammaire EBNF et la hiérarchie de priorités (`OU < ET < NON < comparaison < +- < */ < primaire`).
- **Générateur SQL** (`sql_generator/generator.py`) : produit du SQL PostgreSQL paramétré (`%s`) avec séparation stricte entre SQL et valeurs, validation par liste blanche des identifiants, support de `AVG`, `SUM`, `COUNT(*)`, `MIN`, `MAX`, `TAUX` (0–100 via `FILTER (WHERE ...)`), `RAPPORT` (division décimale protégée par `NULLIF`), `JOIN` validés (`gd` / `ga`), combinaison unique dans `WHERE`, `GROUP BY` (y compris colonnes calculées explicitement déclarées comme `mois`) et `ORDER BY`.

---

## 9. Contrats d'intégration avec les autres membres

- **Membre 1 (Base de données / Schéma)** : expose une classe respectant `SchemaContract` (`has_table`, `get_table`, `has_column`) et exécute `SQLResult.sql` avec `SQLResult.params` via `psycopg2`.
- **Membre 3 (Analyse sémantique)** : reçoit `Program` + `Schema` et produit un `ValidatedProgram` contenant `source_alias`, `allowed_columns`, `computed_columns` (ex. `mois -> EXTRACT(MONTH FROM c.date_circulation)`), `joins` (`JoinInfo`), `station_filters` (`StationFilterMapping`) et `allowed_kpi_names`.
- **Membre 4 (Interface graphique)** : appelle directement `Lexer`, `Parser` et `SQLGenerator` et affiche les tokens, l'AST (`ast.pretty()`), les erreurs (`LexicalError`, `RailKPISyntaxError`, `SQLGenerationError`), le SQL et les paramètres.

> **Note importante** : l'adaptateur `build_demo_validated_program()` présent dans `main.py` sert uniquement à démontrer la chaîne complète localement sans PostgreSQL ni module sémantique. Il n'effectue **pas** de véritable analyse sémantique.

---

## 10. Limites actuelles

- Les tables, colonnes et jointures réelles doivent être fournies et validées par les membres 1 et 3.
- Aucune exécution PostgreSQL directe n'est incluse dans ce module.
- La comparaison `=` / `<>` avec `NULL` est automatiquement traduite en `IS NULL` / `IS NOT NULL` lors de la génération SQL.
- Le mot-clé `=` est tokenisé comme `OPERATOR` de manière cohérente à la fois pour la définition de KPI et pour les comparaisons.

---

## 11. Documentation détaillée

- [Grammaire EBNF et tokens](docs/grammaire.md)
- [Architecture du module](docs/architecture.md)
- [Structures de l'AST](docs/ast.md)
- [Stratégie et exécution des tests](docs/tests.md)
