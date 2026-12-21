# Structures de l'AST RailKPI

L'AST est défini dans `parser/ast_nodes.py` à l'aide de `@dataclass(frozen=True)`. Il est totalement indépendant de PostgreSQL et du générateur SQL.

## 1. Diagramme des relations

```mermaid
classDiagram
    Program "1" --> "1..*" Query : queries
    Query "1" --> "1..*" KPI : kpis
    Query "1" --> "0..*" StationFilter : via
    Query "1" --> "0..1" Expression : where
    Query "1" --> "0..1" OrderBy : order_by
    KPI "1" --> "1" Expression : expression
    UnaryOp --> Expression : operand
    BinaryOp --> Expression : left / right
    FunctionCall --> "0..*" Expression : arguments
```

## 2. Nœuds structurels

| Classe | Attributs | Description |
|--------|-----------|-------------|
| `Program` | `queries: list[Query]` | Racine représentant un script (une ou plusieurs requêtes séparées par `;`). Fournit `.pretty()`. |
| `Query` | `kpis: list[KPI]`, `source: str`, `via: list[StationFilter]`, `where: Expression \| None`, `group_by: str \| None`, `order_by: OrderBy \| None` | Représente une requête `ANALYSER ... DEPUIS ...`. |
| `KPI` | `name: str`, `expression: Expression` | Définition d'un indicateur KPI nommé. |
| `StationFilter` | `role: "DEPART" \| "ARRIVEE"`, `station: str` | Filtre de gare issu de la clause `VIA`, conservant explicitement le rôle. |
| `OrderBy` | `kpi_name: str`, `direction: "ASC" \| "DESC"` | Clause de tri (`ASC` par défaut). |

## 3. Nœuds d'expression

| Classe | Attributs | Description |
|--------|-----------|-------------|
| `Literal` | `value: int \| float \| str \| bool \| None`, `value_type: "INT" \| "FLOAT" \| "STRING" \| "BOOL" \| "NULL"` | Valeur constante convertie en type Python natif. |
| `Identifier` | `name: str` | Référence à une colonne ou un KPI. |
| `UnaryOp` | `operator: str`, `operand: Expression` | Opération unaire (`NON`). |
| `BinaryOp` | `operator: str`, `left: Expression`, `right: Expression` | Opération binaire logique (`ET`, `OU`), comparative (`=`, `<>`, `<`, `>`, `<=`, `>=`) ou arithmétique (`+`, `-`, `*`, `/`). |
| `FunctionCall` | `name: str`, `arguments: list[Expression]` | Appel à `MOYENNE`, `SOMME`, `COMPTER`, `MIN`, `MAX`, `TAUX` ou `RAPPORT`. |

## 4. Affichage arborescent

La fonction `format_ast(node)` (et la méthode `program.pretty()`) produit une représentation hiérarchique lisible :

```text
Program(
  Query(source='circulation')
    kpis:
      KPI(name='retard_moyen')
        FunctionCall(name='MOYENNE')
          Identifier(name='retard_minutes')
    where:
      BinaryOp(op='>')
        Identifier(name='retard_minutes')
        Literal(value=10, type='INT')
)
```
