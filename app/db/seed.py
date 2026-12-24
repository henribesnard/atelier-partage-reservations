"""Données de démonstration, toutes fictives.

Elles sont insérées par la migration ``0001`` dans la même transaction que la
création du schéma, donc une seule fois, sur une base neuve. Les mots de passe
fictifs sont documentés dans le README ; seules leurs empreintes ``scrypt``
précalculées (voir ``app.passwords``) figurent ici.
"""

from __future__ import annotations

import sqlite3

DEMO_USERS: tuple[dict[str, str], ...] = (
    {
        "login": "membre1",
        "display_name": "Camille Démo",
        "role": "membre",
        "password_hash": "scrypt$n=16384,r=8,p=1$ENoJmiuqUQDSZOBtyw8HfA==$POrtBuyL3bk6OFLPGaBNFwok0UYrzVkRyjHAtr7fPqo=",
    },
    {
        "login": "membre2",
        "display_name": "Dominique Démo",
        "role": "membre",
        "password_hash": "scrypt$n=16384,r=8,p=1$OKvOHQjkIH19DTdN4wiazA==$/oe5daYijgIzlqEZ23F4EctpQW9AJPUSwrw/UskfPRo=",
    },
    {
        "login": "admin",
        "display_name": "Alex Démo (administration)",
        "role": "administrateur",
        "password_hash": "scrypt$n=16384,r=8,p=1$efHUNxJacEnOewq0y2J2Jg==$NxAblipAAPvjgLeg/VvBt48w9SuG31UwyJ2bBUVPCRk=",
    },
)

DEMO_RESOURCES: tuple[dict[str, object], ...] = (
    {
        "type": "salle",
        "name": "Salle Démo Azur",
        "description": "Grande salle fictive pour les réunions et ateliers collectifs.",
        "capacity": 20,
        "usage_info": "Rez-de-chaussée fictif, accès de plain-pied, tableau blanc fixe.",
    },
    {
        "type": "salle",
        "name": "Salle Démo Bruyère",
        "description": "Petite salle fictive pour les entretiens et le travail au calme.",
        "capacity": 6,
        "usage_info": "Premier étage fictif, clé à demander à l'accueil, écran mural.",
    },
    {
        "type": "salle",
        "name": "Salle Démo Cèdre",
        "description": "Atelier fictif équipé d'établis pour les travaux manuels.",
        "capacity": 10,
        "usage_info": "Sous-sol fictif, chaussures fermées obligatoires, aspiration fixe.",
    },
    {
        "type": "equipement",
        "name": "Perceuse Démo n° 1",
        "description": "Perceuse visseuse fictive avec deux batteries.",
        "capacity": None,
        "usage_info": None,
    },
    {
        "type": "equipement",
        "name": "Vidéoprojecteur Démo",
        "description": "Vidéoprojecteur portable fictif avec câble HDMI.",
        "capacity": None,
        "usage_info": None,
    },
    {
        "type": "equipement",
        "name": "Machine à coudre Démo",
        "description": "Machine à coudre fictive, fils et aiguilles fournis.",
        "capacity": None,
        "usage_info": None,
    },
)


def insert_demo_data(connection: sqlite3.Connection, created_at: str) -> None:
    """Insère les comptes et ressources fictifs.

    Appelée par le moteur de migration à l'intérieur de la transaction de la
    migration ``0001`` ; ne fait ni ``BEGIN`` ni ``COMMIT``.
    """
    connection.executemany(
        "INSERT INTO user (login, display_name, role, password_hash, created_at) "
        "VALUES (:login, :display_name, :role, :password_hash, :created_at)",
        [{**user, "created_at": created_at} for user in DEMO_USERS],
    )
    connection.executemany(
        "INSERT INTO resource (type, name, description, capacity, usage_info, status, created_at) "
        "VALUES (:type, :name, :description, :capacity, :usage_info, 'active', :created_at)",
        [{**resource, "created_at": created_at} for resource in DEMO_RESOURCES],
    )
