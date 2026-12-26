"""Teste la chaîne complète sur les exemples."""

from pathlib import Path

from lexer.lexer import Lexer, LexicalError
from parser.parser import Parser, RailKPISyntaxError
from sql_generator.generator import SQLGenerationError, SQLGenerator

from .analyseur import analyser
from .schema_demo import DemoSchema

for fichier in sorted(Path("examples").glob("*.rk")):
    print(f"\n===== {fichier.name} =====")
    try:
        script = fichier.read_text(encoding="utf-8")
        programme = Parser(Lexer(script).tokenize()).parse()
        valide, erreurs = analyser(programme, DemoSchema())
        if erreurs:
            for erreur in erreurs:
                print("ERREUR :", erreur)
        else:
            print(SQLGenerator().generate(valide).sql)
    except (LexicalError, RailKPISyntaxError, SQLGenerationError) as exc:
        print("ÉCHEC :", exc)