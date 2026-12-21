# Grammaire du langage RailKPI

## 1. Catégories de tokens

| Type (`TokenType`) | Description | Exemples |
|--------------------|-------------|----------|
| `KEYWORD` | Mot-clé réservé (insensible à la casse, normalisé en majuscules) | `ANALYSER`, `DEPUIS`, `ET`, `DEPART` |
| `FUNCTION` | Nom de fonction reconnu (insensible à la casse, normalisé en majuscules) | `MOYENNE`, `TAUX`, `RAPPORT` |
| `ID` | Identifiant (table, colonne, KPI — casse préservée) | `circulation`, `retard_minutes` |
| `NOMBRE` | Entier ou nombre décimal | `10`, `3.14` |
| `CHAINE` | Chaîne de caractères entre guillemets doubles | `"Rabat"`, `"2026-01-01"` |
| `OPERATOR` | Opérateur de comparaison ou arithmétique | `=`, `<>`, `<`, `>`, `<=`, `>=`, `+`, `-`, `*`, `/` |
| `PUNCTUATION` | Symbole de ponctuation | `(`, `)`, `,`, `;` |
| `EOF` | Marqueur de fin de script | `""` |

> **Remarque sur `=`** : `=` est utilisé à la fois pour affecter une expression à un KPI (`KPI x = ...`) et comme opérateur de comparaison (`annule = FAUX`). Pour éviter toute ambiguïté lexicale, il est toujours tokenisé comme `OPERATOR`.

Chaque token conserve obligatoirement : `type`, `value`, `line` et `column`.

## 2. Mots-clés réservés

`ANALYSER`, `KPI`, `DEPUIS`, `VIA`, `FILTRER`, `GROUPER_PAR`, `TRIER_PAR`, `ET`, `OU`, `NON`, `ASC`, `DESC`, `VRAI`, `FAUX`, `NULL`, `DEPART`, `ARRIVEE`.

## 3. Fonctions reconnues

| Fonction | Signature syntaxique | Traduction PostgreSQL |
|----------|----------------------|-----------------------|
| `MOYENNE` | `MOYENNE(identifiant)` | `AVG(col)` |
| `SOMME` | `SOMME(identifiant)` | `SUM(col)` |
| `COMPTER` | `COMPTER()` | `COUNT(*)` |
| `MIN` | `MIN(identifiant)` | `MIN(col)` |
| `MAX` | `MAX(identifiant)` | `MAX(col)` |
| `TAUX` | `TAUX(expression)` | `100.0 * COUNT(*) FILTER (WHERE cond) / NULLIF(COUNT(*), 0)` |
| `RAPPORT` | `RAPPORT(expression, expression)` | `1.0 * a / NULLIF(b, 0)` |

## 4. Opérateurs et priorités

Les opérateurs multi-caractères (`<=`, `>=`, `<>`) sont reconnus **avant** les opérateurs à un caractère (`<`, `>`, `=`).

Priorité des opérateurs (de la plus forte à la plus faible) :

1. Parenthèses `( ... )` et primaires
2. `NON` (unaire, associatif à droite)
3. `*`, `/` (associatif à gauche)
4. `+`, `-` (associatif à gauche)
5. `=`, `<>`, `<`, `>`, `<=`, `>=`
6. `ET` (associatif à gauche)
7. `OU` (associatif à gauche)

## 5. Commentaires

- Commentaire simple : `-- jusqu'à la fin de la ligne`
- Commentaire multiligne : `/* sur une ou plusieurs lignes */`

Les commentaires ne génèrent aucun token mais les numéros de ligne et de colonne sont rigoureusement mis à jour.

## 6. Grammaire EBNF

```ebnf
PROGRAMME       ::= REQUETE (";" REQUETE)* ";"? EOF

REQUETE         ::= "ANALYSER" LISTE_KPI
                    "DEPUIS" IDENTIFIANT
                    VIA_CLAUSE?
                    FILTRE_CLAUSE?
                    GROUP_CLAUSE?
                    ORDER_CLAUSE?

LISTE_KPI       ::= KPI ("," KPI)*

KPI             ::= "KPI" IDENTIFIANT "=" EXPRESSION

VIA_CLAUSE      ::= "VIA" CONDITION_GARE ("ET" CONDITION_GARE)*

CONDITION_GARE  ::= "DEPART" "(" CHAINE ")"
                  | "ARRIVEE" "(" CHAINE ")"

FILTRE_CLAUSE   ::= "FILTRER" EXPRESSION

GROUP_CLAUSE    ::= "GROUPER_PAR" IDENTIFIANT

ORDER_CLAUSE    ::= "TRIER_PAR" IDENTIFIANT ("ASC" | "DESC")?

EXPRESSION      ::= OR_EXPR

OR_EXPR         ::= AND_EXPR ("OU" AND_EXPR)*

AND_EXPR        ::= NOT_EXPR ("ET" NOT_EXPR)*

NOT_EXPR        ::= "NON" NOT_EXPR
                  | COMPARAISON

COMPARAISON     ::= ADD_EXPR (OP_COMPARAISON ADD_EXPR)?

ADD_EXPR        ::= MULT_EXPR (("+" | "-") MULT_EXPR)*

MULT_EXPR       ::= PRIMAIRE (("*" | "/") PRIMAIRE)*

PRIMAIRE        ::= FONCTION
                  | IDENTIFIANT
                  | NOMBRE
                  | CHAINE
                  | "VRAI"
                  | "FAUX"
                  | "NULL"
                  | "(" EXPRESSION ")"

FONCTION        ::= "TAUX" "(" EXPRESSION ")"
                  | "RAPPORT" "(" EXPRESSION "," EXPRESSION ")"
                  | "MOYENNE" "(" IDENTIFIANT ")"
                  | "SOMME" "(" IDENTIFIANT ")"
                  | "COMPTER" "(" ")"
                  | "MIN" "(" IDENTIFIANT ")"
                  | "MAX" "(" IDENTIFIANT ")"

OP_COMPARAISON  ::= "=" | "<>" | "<" | ">" | "<=" | ">="
```
