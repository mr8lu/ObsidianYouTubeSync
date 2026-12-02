"""Seed group 5: Pets and Animals, Hobbies and Crafts, Kids and Family, Vlogs and Personal."""

DOMAINS_GROUP_5 = {
    "Pets and Animals": {
        "_id_slug": "pets-and-animals",
        "_aliases": ["Pets", "Animals"],
        "_description": "Companion pets, veterinary care, aquariums, livestock, and animal behavior.",
        "children": {
            "Dogs and Canine Care": {
                "_id_slug": "dogs",
                "children": {
                    "Dog Training and Behavior": {"_aliases": ["DogTraining"]},
                    "Dog Breeds and Grooming": {"_aliases": ["DogGrooming"]},
                },
            },
            "Cats and Feline Care": {
                "_id_slug": "cats",
                "children": {
                    "Cat Behavior and Enrichment": {"_aliases": ["CatCare"]},
                    "Kitten Rescue and Fostering": {"_aliases": ["CatRescue"]},
                },
            },
            "Aquariums, Reptiles and Exotic Pets": {
                "_id_slug": "aquariums-and-exotics",
                "children": {
                    "Aquascaping and Fishkeeping": {"_aliases": ["Aquariums", "ReefTank"]},
                    "Reptiles, Amphibians and Terrariums": {"_aliases": ["Herpetology", "Terrariums"]},
                    "Birds and Small Mammals": {"_aliases": ["Parrots", "Hamsters"]},
                },
            },
            "Veterinary Medicine and Animal Rescue": {
                "_id_slug": "vet-and-rescue",
                "children": {
                    "Veterinary Stories and Pet Health": {"_aliases": ["VetMed"]},
                    "Animal Shelters and Wildlife Rehab": {"_aliases": ["AnimalRescue"]},
                },
            },
            "Horses and Equestrian": {
                "_id_slug": "equestrian",
                "children": {
                    "Horse Riding and Training": {"_aliases": ["Horsemanship"]},
                    "Farrier and Hoof Care": {"_aliases": ["HoofTrimming"]},
                },
            },
            "Homesteading and Farm Animals": {
                "_id_slug": "farm-animals",
                "children": {
                    "Backyard Chickens and Beekeeping": {"_aliases": ["Beekeeping", "Poultry"]},
                    "Livestock and Ranching": {"_aliases": ["DairyFarming"]},
                },
            },
        },
    },
    "Hobbies and Crafts": {
        "_id_slug": "hobbies-and-crafts",
        "_aliases": ["Hobbies", "Crafts"],
        "_description": "Maker projects, woodworking, 3D printing, textiles, models, and collecting.",
        "children": {
            "Woodworking and Metalworking": {
                "_id_slug": "woodworking-and-metal",
                "children": {
                    "Fine Woodworking and Cabinetry": {"_aliases": ["Woodworking", "Carpentry"]},
                    "Machining, Welding and Blacksmithing": {"_aliases": ["Metalworking", "CNC"]},
                },
            },
            "3D Printing and Maker Electronics": {
                "_id_slug": "maker-and-3d-printing",
                "children": {
                    "3D Printing and CAD": {"_aliases": ["3DPrinting", "CADDesign"]},
                    "Arduino, Raspberry Pi and Soldering": {"_aliases": ["DIYElectronics"]},
                },
            },
            "Fiber Arts, Sewing and Leathercraft": {
                "_id_slug": "textiles-and-fiber",
                "children": {
                    "Knitting, Crochet and Embroidery": {"_aliases": ["Knitting", "Crochet"]},
                    "Sewing, Quilting and Cosplay": {"_aliases": ["CosplayMaking", "Tailoring"]},
                    "Leatherworking and Bookbinding": {"_aliases": ["Leathercraft"]},
                },
            },
            "Scale Models, Miniatures and RC": {
                "_id_slug": "models-and-miniatures",
                "children": {
                    "Miniature Painting and Dioramas": {"_aliases": ["WarhammerPainting", "Dioramas"]},
                    "Scale Modeling and Gunpla": {"_aliases": ["Gunpla", "ModelTrains"]},
                    "RC Planes, Cars and FPV": {"_aliases": ["RCHobbies", "FPVDrones"]},
                },
            },
            "Puzzles, Magic and Speedcubing": {
                "_id_slug": "puzzles-and-magic",
                "children": {
                    "Rubiks Cubes and Mechanical Puzzles": {"_aliases": ["Speedcubing"]},
                    "Cardistry, Magic and Chess": {"_aliases": ["Chess", "SleightOfHand"]},
                },
            },
            "Collecting and Antiques": {
                "_id_slug": "collecting",
                "children": {
                    "Coins, Stamps and Memorabilia": {"_aliases": ["Numismatics"]},
                    "Toy and Vintage Restoration": {"_aliases": ["ToolRestoration"]},
                },
            },
        },
    },
    "Kids and Family": {
        "_id_slug": "kids-and-family",
        "_aliases": ["Family", "Parenting"],
        "_description": "Parenting, early childhood education, family activities, and children's media.",
        "children": {
            "Parenting and Child Development": {
                "_id_slug": "parenting",
                "children": {
                    "Pregnancy, Baby and Toddler Care": {"_aliases": ["BabyCare"]},
                    "Gentle Parenting and Teen Advice": {"_aliases": ["ChildPsychology"]},
                },
            },
            "Early Childhood Learning": {
                "_id_slug": "early-learning",
                "children": {
                    "Nursery Rhymes and Kids Songs": {"_aliases": ["KidsMusic"]},
                    "Reading, Phonics and Counting": {"_aliases": ["PreschoolLearning"]},
                },
            },
            "Kids Science and Curiosity": {
                "_id_slug": "kids-science",
                "children": {
                    "Fun Science Experiments for Kids": {"_aliases": ["KidsSTEM"]},
                    "Dinosaurs, Space and Animals for Kids": {"_aliases": ["KidsNature"]},
                },
            },
            "Kids Animation and Stories": {
                "_id_slug": "kids-animation",
                "children": {
                    "Animated Cartoons for Kids": {"_aliases": ["KidsCartoons"]},
                    "Bedtime Stories and Read-Alouds": {"_aliases": ["Storytime"]},
                },
            },
            "Toys, Crafts and Family Play": {
                "_id_slug": "family-activities",
                "children": {
                    "LEGO and Building Toys": {"_aliases": ["LegoBuilds"]},
                    "Arts and Crafts for Kids": {"_aliases": ["FamilyCrafts"]},
                },
            },
            "Homeschooling and Family Life": {
                "_id_slug": "homeschooling",
                "children": {
                    "Homeschool Curricula and Tips": {"_aliases": ["Homeschool"]},
                    "Family Traditions and Holidays": {"_aliases": ["HolidayPlanning"]},
                },
            },
        },
    },
    "Vlogs and Personal": {
        "_id_slug": "vlogs-and-personal",
        "_aliases": ["Vlogs", "Personal"],
        "_description": "Daily vlogs, creator lifestyle, life milestones, ASMR, and personal storytelling.",
        "children": {
            "Daily and Lifestyle Vlogs": {
                "_id_slug": "daily-vlogs",
                "children": {
                    "Day in the Life": {"_aliases": ["DayInTheLife", "SilentVlogs"]},
                    "Weekly Recaps and Routines": {"_aliases": ["MorningRoutine"]},
                },
            },
            "Student and Campus Life": {
                "_id_slug": "student-vlogs",
                "children": {
                    "Study With Me and Grad School": {"_aliases": ["StudyWithMe", "CollegeVlogs"]},
                    "Dorm Tours and Admissions": {"_aliases": ["UniLife"]},
                },
            },
            "Work, Tech and Creator Life": {
                "_id_slug": "creator-life",
                "children": {
                    "Software Engineer and Office Vlogs": {"_aliases": ["TechVlog"]},
                    "YouTube Creator Behind-the-Scenes": {"_aliases": ["CreatorEconomy"]},
                },
            },
            "Moving, Expat and Cultural Life": {
                "_id_slug": "expat-life",
                "children": {
                    "Living Abroad and Expat Diaries": {"_aliases": ["ExpatVlogs"]},
                    "Apartment Hunting and Moving Vlogs": {"_aliases": ["MovingVlog"]},
                },
            },
            "Personal Essays and Reflections": {
                "_id_slug": "personal-essays",
                "children": {
                    "Life Updates, Q&A and Milestones": {"_aliases": ["LifeUpdate"]},
                    "Digital Minimalism and Journaling": {"_aliases": ["Journaling"]},
                },
            },
            "ASMR, Ambience and Relaxation": {
                "_id_slug": "asmr-and-ambience",
                "children": {
                    "ASMR Triggers and Roleplay": {"_aliases": ["ASMR"]},
                    "Cozy Ambience and Background Soundscapes": {"_aliases": ["WhiteNoise", "CafeAmbience"]},
                },
            },
        },
    },
}
