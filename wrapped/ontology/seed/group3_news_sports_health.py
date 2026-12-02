"""Seed group 3: News and Politics, Sports, Health and Fitness, Nature and Environment."""

DOMAINS_GROUP_3 = {
    "News and Politics": {
        "_id_slug": "news-and-politics",
        "_aliases": ["Politics", "News"],
        "_description": "Current events, geopolitics, public policy, law, and civic activism.",
        "children": {
            "International Relations": {
                "_aliases": ["InternationalRelations", "Politics/InternationalRelations", "Geopolitics"],
                "children": {
                    "Diplomacy and Treaties": {"_aliases": ["ForeignPolicy"]},
                    "Global Conflicts and Defense": {"_aliases": ["SecurityStudies"]},
                    "Regional Affairs": {"_aliases": ["Regional", "Other/Regional", "WorldNews"]},
                },
            },
            "Public Policy and Governance": {
                "_id_slug": "policy",
                "_aliases": ["Policy", "Politics/Policy"],
                "children": {
                    "Domestic Policy and Legislation": {"_aliases": ["GovernmentPolicy"]},
                    "Urban Planning and Transit": {"_aliases": ["Urbanism", "PublicTransit"]},
                    "Healthcare and Social Policy": {"_aliases": ["SocialPolicy"]},
                },
            },
            "Activism and Social Movements": {
                "_id_slug": "activism",
                "_aliases": ["Activism", "Politics/Activism"],
                "children": {
                    "Civil Rights and Justice": {"_aliases": ["SocialJustice", "HumanRights"]},
                    "Labor and Community Organizing": {"_aliases": ["LaborUnions"]},
                },
            },
            "Political Philosophy and Theory": {
                "_id_slug": "political-philosophy",
                "_aliases": ["PoliticalPhilosophy", "Politics/PoliticalPhilosophy"],
                "children": {
                    "Democratic Theory": {"_aliases": ["CivicTheory"]},
                    "Ideologies and Political History": {"_aliases": ["PoliticalTheory"]},
                },
            },
            "Elections and Campaigns": {
                "_id_slug": "elections",
                "children": {
                    "Polling and Electoral Analysis": {"_aliases": ["ElectionCoverage"]},
                    "Debates and Political Commentary": {"_aliases": ["PoliticalCommentary"]},
                },
            },
            "Law and Journalism": {
                "_id_slug": "law-and-journalism",
                "children": {
                    "Legal Analysis and Courts": {"_aliases": ["LawTube", "ConstitutionalLaw"]},
                    "Investigative Journalism": {"_aliases": ["MediaLiteracy", "BreakingNews"]},
                },
            },
        },
    },
    "Sports": {
        "_aliases": ["Entertainment/Sports"],
        "_description": "Team sports, athletics, combat sports, motorsports, and outdoor recreation.",
        "children": {
            "Football": {
                "_aliases": ["Entertainment/Sports/Football", "AmericanFootball", "NFL"],
                "children": {
                    "NFL and Pro Football": {"_aliases": ["ProFootball"]},
                    "College Football": {"_aliases": ["CFB"]},
                    "Football Film Breakdown": {"_aliases": ["GridironStrategy"]},
                },
            },
            "Basketball": {
                "_aliases": ["Entertainment/Sports/Basketball", "NBA"],
                "children": {
                    "NBA and Pro Basketball": {"_aliases": ["BasketballHighlights"]},
                    "Basketball Analytics and Tactics": {"_aliases": ["HoopsAnalysis"]},
                    "Streetball and Skills": {"_aliases": ["BasketballTraining"]},
                },
            },
            "Soccer": {
                "_aliases": ["Entertainment/Sports/Soccer", "AssociationFootball"],
                "children": {
                    "European Leagues and Champions League": {"_aliases": ["PremierLeague", "UCL"]},
                    "International Tournaments": {"_aliases": ["WorldCup"]},
                    "Soccer Tactics and Transfers": {"_aliases": ["FootballTactics"]},
                },
            },
            "Combat Sports and Martial Arts": {
                "_id_slug": "martial-arts",
                "_aliases": ["MartialArts", "Entertainment/Sports/MartialArts", "MMA"],
                "children": {
                    "Mixed Martial Arts": {"_aliases": ["UFC"]},
                    "Boxing": {"_aliases": ["ProBoxing"]},
                    "Grappling and Traditional Martial Arts": {"_aliases": ["BJJ", "Judo", "Karate"]},
                },
            },
            "Racquet, Bat and Precision Sports": {
                "_id_slug": "racquet-and-bat-sports",
                "children": {
                    "Baseball and Cricket": {"_aliases": ["MLB", "Cricket"]},
                    "Tennis and Pickleball": {"_aliases": ["Tennis", "Badminton"]},
                    "Golf": {"_aliases": ["PGA", "GolfInstruction"]},
                },
            },
            "Endurance, Winter and Extreme Sports": {
                "_id_slug": "endurance-and-extreme",
                "children": {
                    "Running, Cycling and Triathlon": {"_aliases": ["Marathon", "ProCycling"]},
                    "Snowboarding, Skiing and Ice Hockey": {"_aliases": ["WinterSports", "NHL"]},
                    "Skateboarding, Surfing and Climbing": {"_aliases": ["ActionSports", "Bouldering"]},
                },
            },
        },
    },
    "Health and Fitness": {
        "_id_slug": "health-and-fitness",
        "_aliases": ["Health"],
        "_description": "Physical fitness, mental health, nutrition, longevity, and personal wellness.",
        "children": {
            "Fitness and Training": {
                "_id_slug": "fitness",
                "_aliases": ["Fitness", "Health/Fitness", "Entertainment/Sports/Fitness"],
                "children": {
                    "Strength Training and Bodybuilding": {"_aliases": ["Weightlifting", "Hypertrophy"]},
                    "Calisthenics and Bodyweight": {"_aliases": ["Calisthenics", "HIIT"]},
                    "Yoga, Pilates and Mobility": {"_aliases": ["Yoga", "Stretching"]},
                    "Cardio and Endurance Training": {"_aliases": ["AerobicTraining"]},
                },
            },
            "Nutrition and Diet": {
                "_id_slug": "nutrition",
                "_aliases": ["Nutrition", "Health/Nutrition"],
                "children": {
                    "Macros and Sports Nutrition": {"_aliases": ["Dietetics", "Supplements"]},
                    "Healthy Meal Planning": {"_aliases": ["CleanEating"]},
                    "Metabolic Health and Fasting": {"_aliases": ["IntermittentFasting"]},
                },
            },
            "Mental Health": {
                "_aliases": ["MentalHealth", "Health/MentalHealth"],
                "children": {
                    "Anxiety, Stress and Burnout": {"_aliases": ["StressManagement"]},
                    "Therapy and Emotional Regulation": {"_aliases": ["Psychotherapy", "CBT"]},
                    "ADHD and Neurodiversity": {"_aliases": ["Neurodiversity"]},
                },
            },
            "Wellness and Longevity": {
                "_id_slug": "wellness",
                "_aliases": ["Wellness", "Health/Wellness"],
                "children": {
                    "Sleep Science and Recovery": {"_aliases": ["SleepHygiene"]},
                    "Meditation and Mindfulness": {"_aliases": ["Mindfulness", "Breathwork"]},
                    "Longevity and Healthy Aging": {"_aliases": ["Biohacking", "PreventiveHealth"]},
                },
            },
            "Physical Therapy and Ergonomics": {
                "_id_slug": "physical-therapy",
                "children": {
                    "Posture and Ergonomics": {"_aliases": ["BackPain", "DeskErgonomics"]},
                    "Injury Rehab and Sports Medicine": {"_aliases": ["Physiotherapy"]},
                },
            },
            "Personal Healthcare": {
                "_id_slug": "personal-healthcare",
                "children": {
                    "Patient Education": {"_aliases": ["MedicalExplainers"]},
                    "Dental and Vision Care": {"_aliases": ["OralHealth"]},
                },
            },
        },
    },
    "Nature and Environment": {
        "_id_slug": "nature-and-environment",
        "_aliases": ["Environment", "Nature"],
        "_description": "Climate change, sustainability, ecosystems, wildlife, and conservation.",
        "children": {
            "Climate Change": {
                "_aliases": ["ClimateChange", "Environment/ClimateChange"],
                "children": {
                    "Decarbonization and Clean Energy": {"_aliases": ["RenewableEnergy", "SolarAndWind"]},
                    "Climate Policy and Adaptation": {"_aliases": ["ClimateAction", "CarbonFootprint"]},
                },
            },
            "Sustainability": {
                "_aliases": ["Environment/Sustainability"],
                "children": {
                    "Circular Economy and Zero Waste": {"_aliases": ["ZeroWaste", "Recycling"]},
                    "Sustainable Agriculture": {"_aliases": ["Permaculture", "RegenerativeFarming"]},
                },
            },
            "Wildlife": {
                "_aliases": ["Environment/Wildlife"],
                "children": {
                    "Marine Wildlife": {"_aliases": ["OceanLife", "CoralReefs"]},
                    "Terrestrial Ecosystems": {"_aliases": ["Rainforests", "SavannaWildlife"]},
                    "Birdwatching and Ornithology": {"_aliases": ["Birding"]},
                },
            },
            "Conservation": {
                "_aliases": ["Environment/Conservation"],
                "children": {
                    "Rewilding and Habitat Restoration": {"_aliases": ["Rewilding", "Reforestation"]},
                    "Endangered Species Protection": {"_aliases": ["Biodiversity"]},
                },
            },
            "Natural Phenomena and Landscapes": {
                "_id_slug": "natural-phenomena",
                "children": {
                    "Extreme Weather and Disasters": {"_aliases": ["StormChasing", "Volcanoes"]},
                    "National Parks and Wilderness": {"_aliases": ["NationalParks"]},
                },
            },
            "Botany and Fungi": {
                "_id_slug": "botany-and-fungi",
                "children": {
                    "Plant Biology and Forestry": {"_aliases": ["Botany", "Forestry"]},
                    "Mycology and Foraging": {"_aliases": ["Mushrooms", "Foraging"]},
                },
            },
        },
    },
}
