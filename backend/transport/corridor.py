"""Lignes du corridor Grand-Bassam <-> Treichville, les seules couvertes par le témoignage (Docs/terrain-corridor.md).

Identifiants GTFS des 20 lignes de data/corridor-bassam (stables d'une version à l'autre). Pour les autres lignes,
le moteur n'a pas d'information : attente arbitraire signalée, temps du GTFS, pas d'heures de service.
"""
LIGNES_TEMOIGNAGE = frozenset({
    "10406129", "10406621", "10647737", "11535716", "13463948", "15284543", "15342017", "15408315", "15413303",
    "15413390", "15426821", "15444285", "15444762", "15444869", "15463395", "15463505", "15771165", "15799862",
    "15800183", "15810647",
})
