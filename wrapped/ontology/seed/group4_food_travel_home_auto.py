"""Seed group 4: Food and Drink, Travel, Lifestyle and Home, Automotive."""

DOMAINS_GROUP_4 = {
    "Food and Drink": {
        "_id_slug": "food-and-drink",
        "_aliases": ["Food", "Entertainment/Lifestyle/Food", "Culinary"],
        "_description": "Cooking, baking, world cuisines, beverages, and food culture.",
        "children": {
            "Home Cooking and Recipes": {
                "_id_slug": "home-cooking",
                "children": {
                    "Quick and Weeknight Meals": {"_aliases": ["MealPrep", "EasyRecipes"]},
                    "Culinary Techniques and Knife Skills": {"_aliases": ["FoodScience", "CookingTips"]},
                    "Grilling, BBQ and Smoking": {"_aliases": ["Barbecue"]},
                },
            },
            "Baking and Pastry": {
                "_id_slug": "baking",
                "children": {
                    "Bread and Sourdough": {"_aliases": ["ArtisanBread", "Fermentation"]},
                    "Cakes, Cookies and Desserts": {"_aliases": ["Pastry", "BakingRecipes"]},
                },
            },
            "World Cuisines": {
                "_id_slug": "world-cuisines",
                "children": {
                    "Asian Cuisines": {"_aliases": ["JapaneseFood", "ChineseCooking", "KoreanFood", "IndianFood"]},
                    "European and Mediterranean": {"_aliases": ["ItalianCooking", "FrenchCuisine"]},
                    "Americas and Street Food": {"_aliases": ["MexicanFood", "StreetFood"]},
                },
            },
            "Coffee, Tea and Beverages": {
                "_id_slug": "beverages",
                "children": {
                    "Specialty Coffee and Espresso": {"_aliases": ["CoffeeBrewing", "Barista"]},
                    "Tea Culture": {"_aliases": ["Matcha", "LooseLeafTea"]},
                    "Wine, Craft Beer and Cocktails": {"_aliases": ["Mixology", "Sommelier"]},
                },
            },
            "Restaurants and Food Reviews": {
                "_id_slug": "restaurants",
                "children": {
                    "Fine Dining and Chef Profiles": {"_aliases": ["MichelinGuide"]},
                    "Food Tours and Tasting": {"_aliases": ["RestaurantReviews"]},
                },
            },
            "Special Diets and Plant-Based": {
                "_id_slug": "special-diets",
                "children": {
                    "Vegan and Vegetarian Cooking": {"_aliases": ["PlantBased"]},
                    "Gluten-Free and Allergy-Friendly": {"_aliases": ["GlutenFree"]},
                },
            },
        },
    },
    "Travel": {
        "_aliases": ["Entertainment/Travel"],
        "_description": "Destinations, adventure travel, aviation, cultural exploration, and travel guides.",
        "children": {
            "City Guides and Destinations": {
                "_id_slug": "destinations",
                "children": {
                    "Asia-Pacific Travel": {"_aliases": ["JapanTravel", "SoutheastAsia"]},
                    "European Travel": {"_aliases": ["EuropeBackpacking"]},
                    "Americas and Global Destinations": {"_aliases": ["RoadTrips"]},
                },
            },
            "Backpacking and Budget Travel": {
                "_id_slug": "budget-travel",
                "children": {
                    "Solo Travel and Hostels": {"_aliases": ["SoloTravel"]},
                    "Digital Nomad and Slow Travel": {"_aliases": ["DigitalNomad"]},
                },
            },
            "Aviation, Trains and Transit": {
                "_id_slug": "aviation-and-transit",
                "children": {
                    "Flight Reviews and Airlines": {"_aliases": ["AvGeek", "CommercialAviation"]},
                    "High-Speed Rail and Train Travel": {"_aliases": ["TrainReviews", "RailTravel"]},
                    "Cruises and Maritime": {"_aliases": ["CruiseTravel"]},
                },
            },
            "Outdoor Adventure and Camping": {
                "_id_slug": "outdoor-adventure",
                "children": {
                    "Hiking, Trekking and Mountaineering": {"_aliases": ["Backcountry"]},
                    "Camping, Overlanding and Vanlife": {"_aliases": ["Vanlife", "RVLiving"]},
                },
            },
            "Theme Parks and Attractions": {
                "_id_slug": "theme-parks",
                "children": {
                    "Roller Coasters and Resorts": {"_aliases": ["ThemeParkHistory"]},
                    "Museums and Landmarks": {"_aliases": ["CulturalTourism"]},
                },
            },
            "Luxury Travel and Points": {
                "_id_slug": "luxury-and-points",
                "children": {
                    "Hotels and Resorts": {"_aliases": ["HotelReviews"]},
                    "Travel Hacking and Miles": {"_aliases": ["CreditCardPoints"]},
                },
            },
        },
    },
    "Lifestyle and Home": {
        "_id_slug": "lifestyle-and-home",
        "_aliases": ["Lifestyle", "Entertainment/Lifestyle"],
        "_description": "Home improvement, interior design, gardening, fashion, beauty, and relationships.",
        "children": {
            "Home and Interior Design": {
                "_id_slug": "interior-design",
                "_aliases": ["InteriorDesign", "Arts/Design/InteriorDesign"],
                "children": {
                    "Home Decor and Styling": {"_aliases": ["RoomMakeover"]},
                    "Decluttering and Minimalism": {"_aliases": ["Minimalism", "HomeOrganization"]},
                    "Tiny Homes and Apartment Living": {"_aliases": ["SmallSpaces"]},
                },
            },
            "DIY, Home Improvement and Gardening": {
                "_id_slug": "home-and-garden",
                "_aliases": ["HomeAndGarden", "Entertainment/Lifestyle/HomeAndGarden", "DIY"],
                "children": {
                    "Home Renovation and Repair": {"_aliases": ["HomeImprovement", "PlumbingAndElectrical"]},
                    "Gardening and Houseplants": {"_aliases": ["Gardening", "UrbanGardening", "Houseplants"]},
                    "Smart Home Automation": {"_aliases": ["HomeAssistant", "IoT"]},
                },
            },
            "Fashion and Apparel": {
                "_id_slug": "fashion",
                "_aliases": ["Fashion", "Entertainment/Lifestyle/Fashion", "FashionDesign", "Arts/Design/FashionDesign"],
                "children": {
                    "Personal Style and Wardrobe": {"_aliases": ["Menswear", "Womenswear"]},
                    "Streetwear and Sneakers": {"_aliases": ["Sneakerhead"]},
                    "Thrift, Vintage and Sustainable Fashion": {"_aliases": ["Thrifting"]},
                },
            },
            "Beauty, Grooming and Skincare": {
                "_id_slug": "beauty-and-skincare",
                "_aliases": ["Beauty"],
                "children": {
                    "Skincare Routines and Dermatology": {"_aliases": ["Skincare"]},
                    "Makeup and Cosmetics": {"_aliases": ["MakeupTutorials"]},
                    "Haircare and Fragrance": {"_aliases": ["Perfume", "Grooming"]},
                },
            },
            "Relationships and Social Life": {
                "_id_slug": "relationships",
                "children": {
                    "Dating and Marriage": {"_aliases": ["RelationshipAdvice"]},
                    "Friendship and Social Skills": {"_aliases": ["Charisma", "Etiquette"]},
                },
            },
            "Everyday Carry and Consumer Gear": {
                "_id_slug": "everyday-carry",
                "children": {
                    "EDC, Bags and Stationary": {"_aliases": ["EverydayCarry", "FountainPens"]},
                    "Watches and Accessories": {"_aliases": ["Horology"]},
                },
            },
        },
    },
    "Automotive": {
        "_aliases": ["Cars", "Vehicles"],
        "_description": "Car reviews, electric vehicles, maintenance, motorsports, and motorcycles.",
        "children": {
            "Car Reviews and Buying": {
                "_id_slug": "car-reviews",
                "children": {
                    "New Car Reviews and Comparisons": {"_aliases": ["AutoReviews"]},
                    "Used Cars and Buying Advice": {"_aliases": ["CarMarket"]},
                },
            },
            "Electric and Autonomous Vehicles": {
                "_id_slug": "electric-vehicles",
                "children": {
                    "EV Reviews and Charging": {"_aliases": ["ElectricVehicles", "EVs"]},
                    "Autonomous Driving Tech": {"_aliases": ["SelfDrivingCars"]},
                },
            },
            "Auto Repair, Builds and Detailing": {
                "_id_slug": "repair-and-builds",
                "children": {
                    "DIY Mechanic and Diagnostics": {"_aliases": ["CarRepair", "Wrenching"]},
                    "Project Cars, Tuning and Restorations": {"_aliases": ["CarBuilds", "ClassicCars"]},
                    "Auto Detailing": {"_aliases": ["CarDetailing"]},
                },
            },
            "Motorsports": {
                "_id_slug": "motorsports",
                "children": {
                    "Formula 1 and Open-Wheel": {"_aliases": ["Formula1", "F1"]},
                    "Endurance, Rally and GT Racing": {"_aliases": ["WEC", "SimRacing"]},
                },
            },
            "Motorcycles and Two-Wheelers": {
                "_id_slug": "motorcycles",
                "children": {
                    "Motorcycle Reviews and Riding": {"_aliases": ["MotoVlogs"]},
                    "E-Bikes and Micro-Mobility": {"_aliases": ["EBikes"]},
                },
            },
            "Trucks, Off-Road and Heavy Machinery": {
                "_id_slug": "off-road-and-heavy",
                "children": {
                    "4x4 and Off-Roading": {"_aliases": ["OffRoad"]},
                    "Commercial Vehicles and Tractors": {"_aliases": ["HeavyEquipment"]},
                },
            },
        },
    },
}
