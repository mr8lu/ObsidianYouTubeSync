"""Seed group 1: Technology, Science, Education and Learning, Business and Finance."""

DOMAINS_GROUP_1 = {
    "Technology": {
        "_aliases": ["Tech"],
        "_description": "Computing, software, hardware, artificial intelligence, and digital innovation.",
        "children": {
            "Artificial Intelligence": {
                "_id_slug": "ai",
                "_aliases": ["ArtificialIntelligence", "Technology/ArtificialIntelligence", "AI"],
                "children": {
                    "Machine Learning": {"_aliases": ["MachineLearning", "Technology/ArtificialIntelligence/MachineLearning", "ML"]},
                    "Natural Language Processing": {"_aliases": ["NaturalLanguageProcessing", "Technology/ArtificialIntelligence/NaturalLanguageProcessing", "NLP"]},
                    "Computer Vision": {"_aliases": ["ComputerVision", "Technology/ArtificialIntelligence/ComputerVision"]},
                    "Reinforcement Learning": {"_aliases": ["ReinforcementLearning", "Technology/ArtificialIntelligence/ReinforcementLearning"]},
                    "Generative AI": {"_aliases": ["GenerativeAI", "Technology/ArtificialIntelligence/GenerativeAI", "GenAI"]},
                    "Large Language Models": {"_aliases": ["LargeLanguageModels", "Technology/ArtificialIntelligence/LargeLanguageModels", "LLMs"]},
                    "AI Ethics": {"_aliases": ["AIEthics", "Technology/ArtificialIntelligence/AIEthics"]},
                    "AI Agents": {"_aliases": ["AIAgents", "AutonomousAgents"]},
                },
            },
            "Software Engineering": {
                "_aliases": ["SoftwareEngineering", "Technology/SoftwareEngineering", "Programming", "Coding"],
                "children": {
                    "Web Development": {"_aliases": ["WebDevelopment", "Technology/SoftwareEngineering/WebDevelopment"]},
                    "Mobile Development": {"_aliases": ["MobileDevelopment", "Technology/SoftwareEngineering/MobileDevelopment"]},
                    "DevOps": {"_aliases": ["Technology/SoftwareEngineering/DevOps", "PlatformEngineering"]},
                    "System Design": {"_aliases": ["SystemDesign", "Technology/SoftwareEngineering/SystemDesign", "SoftwareArchitecture"]},
                    "Data Engineering": {"_aliases": ["DataEngineering", "Technology/SoftwareEngineering/DataEngineering"]},
                    "Application Security": {"_id_slug": "security", "_aliases": ["Security", "Technology/SoftwareEngineering/Security", "AppSec"]},
                    "Open Source": {"_aliases": ["OpenSource", "Technology/SoftwareEngineering/OpenSource", "FOSS"]},
                    "APIs": {"_aliases": ["Technology/SoftwareEngineering/APIs", "REST", "GraphQL"]},
                    "Programming Languages": {"_aliases": ["ProgrammingLanguages", "Compilers"]},
                },
            },
            "Hardware": {
                "_aliases": ["Technology/Hardware", "ComputerHardware"],
                "children": {
                    "Semiconductors": {"_aliases": ["Technology/Hardware/Semiconductors", "Chips", "GPUs"]},
                    "Embedded Systems": {"_aliases": ["EmbeddedSystems", "Technology/Hardware/EmbeddedSystems", "Microcontrollers"]},
                    "Computers": {"_aliases": ["Technology/Hardware/Computers", "PCBuilding", "Laptops"]},
                    "Smartphones": {"_aliases": ["MobileDevices", "Phones"]},
                    "Audio Gear": {"_aliases": ["AudioHardware", "Headphones"]},
                },
            },
            "Cloud and Infrastructure": {
                "_id_slug": "cloud-computing",
                "_aliases": ["CloudComputing", "Technology/CloudComputing", "Cloud"],
                "children": {
                    "Cloud Providers": {"_aliases": ["AWS", "GCP", "Azure"]},
                    "Kubernetes and Containers": {"_aliases": ["Kubernetes", "Docker", "Containers"]},
                    "Serverless": {"_aliases": ["ServerlessComputing"]},
                    "Home Lab": {"_aliases": ["Homelab", "SelfHosting"]},
                },
            },
            "Cybersecurity": {
                "_aliases": ["Technology/Cybersecurity", "InfoSec"],
                "children": {
                    "Ethical Hacking": {"_aliases": ["PenetrationTesting", "Pentesting", "CTF"]},
                    "Network Security": {"_aliases": ["NetworkSecurity"]},
                    "Privacy and Encryption": {"_aliases": ["DigitalPrivacy", "Cryptography"]},
                },
            },
            "Data Science": {
                "_aliases": ["DataScience", "Technology/DataScience"],
                "children": {
                    "Data Visualization": {"_aliases": ["DataViz", "BI"]},
                    "Big Data": {"_aliases": ["BigData", "Analytics"]},
                    "Databases": {"_aliases": ["SQL", "NoSQL"]},
                },
            },
            "Robotics and Automation": {
                "_id_slug": "robotics",
                "_aliases": ["Robotics", "Technology/Robotics"],
                "children": {
                    "Humanoid Robots": {"_aliases": ["Humanoids"]},
                    "Drones and UAVs": {"_aliases": ["Drones"]},
                    "Industrial Automation": {"_aliases": ["Automation"]},
                },
            },
            "Blockchain and Web3": {
                "_id_slug": "blockchain",
                "_aliases": ["Blockchain", "Technology/Blockchain", "Web3"],
                "children": {
                    "Smart Contracts": {"_aliases": ["SmartContracts", "DeFi"]},
                    "Distributed Ledgers": {"_aliases": ["ConsensusProtocols"]},
                },
            },
        },
    },
    "Science": {
        "_aliases": ["Sciences"],
        "_description": "Natural, physical, mathematical, medical, and behavioral sciences.",
        "children": {
            "Physics": {
                "_aliases": ["Science/Physics"],
                "children": {
                    "Quantum Physics": {"_aliases": ["QuantumMechanics"]},
                    "Astrophysics": {"_aliases": ["Cosmology"]},
                    "Classical Mechanics": {"_aliases": ["Thermodynamics"]},
                    "Particle Physics": {"_aliases": ["StandardModel"]},
                },
            },
            "Chemistry": {
                "_aliases": ["Science/Chemistry"],
                "children": {
                    "Organic Chemistry": {"_aliases": ["OrganicChemistry"]},
                    "Materials Science": {"_aliases": ["MaterialsScience", "Nanotechnology"]},
                    "Chemical Experiments": {"_aliases": ["LabChemistry"]},
                },
            },
            "Biology": {
                "_aliases": ["Science/Biology"],
                "children": {
                    "Genetics": {"_aliases": ["Science/Biology/Genetics", "Genomics", "CRISPR"]},
                    "Neuroscience": {"_aliases": ["Science/Biology/Neuroscience", "BrainScience"]},
                    "Ecology": {"_aliases": ["Science/Biology/Ecology", "Ecosystems"]},
                    "Microbiology": {"_aliases": ["Virology", "Bacteriology"]},
                    "Evolutionary Biology": {"_aliases": ["Evolution"]},
                },
            },
            "Mathematics": {
                "_aliases": ["Science/Mathematics", "Math"],
                "children": {
                    "Statistics": {"_aliases": ["Science/Mathematics/Statistics", "Probability"]},
                    "Linear Algebra": {"_aliases": ["LinearAlgebra", "Science/Mathematics/LinearAlgebra"]},
                    "Calculus": {"_aliases": ["Science/Mathematics/Calculus", "DifferentialEquations"]},
                    "Number Theory": {"_aliases": ["NumberTheory", "DiscreteMath"]},
                },
            },
            "Space and Astronomy": {
                "_id_slug": "space-exploration",
                "_aliases": ["SpaceExploration", "Science/SpaceExploration", "Astronomy"],
                "children": {
                    "Rocketry and Launch": {"_aliases": ["Rocketry", "Spaceflight"]},
                    "Planetary Science": {"_aliases": ["Exoplanets", "SolarSystem"]},
                    "Telescopes and Observation": {"_aliases": ["JWST", "Stargazing"]},
                },
            },
            "Earth and Climate Science": {
                "_id_slug": "climate-science",
                "_aliases": ["ClimateScience", "Science/ClimateScience", "EarthScience"],
                "children": {
                    "Meteorology": {"_aliases": ["Weather", "AtmosphericScience"]},
                    "Geology": {"_aliases": ["PlateTectonics", "Volcanology"]},
                    "Oceanography": {"_aliases": ["MarineScience"]},
                },
            },
            "Medicine": {
                "_aliases": ["Science/Medicine", "Health/Medicine", "MedicalScience"],
                "children": {
                    "Pharmacology": {"_aliases": ["Science/Medicine/Pharmacology"]},
                    "Surgery": {"_aliases": ["Science/Medicine/Surgery"]},
                    "Public Health": {"_aliases": ["PublicHealth", "Science/Medicine/PublicHealth", "Epidemiology"]},
                    "Clinical Research": {"_aliases": ["MedicalTrials"]},
                },
            },
            "Psychology": {
                "_aliases": ["Science/Psychology"],
                "children": {
                    "Cognitive Psychology": {"_aliases": ["Cognition", "BehavioralScience"]},
                    "Social Psychology": {"_aliases": ["HumanBehavior"]},
                    "Developmental Psychology": {"_aliases": ["DevelopmentalPsychology"]},
                },
            },
        },
    },
    "Education and Learning": {
        "_id_slug": "education-and-learning",
        "_aliases": ["Education"],
        "_description": "Academic study, skill acquisition, tutorials, languages, and personal growth.",
        "children": {
            "Online Learning": {
                "_aliases": ["OnlineLearning", "Education/OnlineLearning", "MOOCs"],
                "children": {
                    "Study Techniques": {"_aliases": ["StudySkills", "SpacedRepetition"]},
                    "Exam Preparation": {"_aliases": ["TestPrep"]},
                    "Career Upskilling": {"_aliases": ["Bootcamps", "Certifications"]},
                },
            },
            "Languages": {
                "_aliases": ["Education/Languages", "LanguageLearning"],
                "children": {
                    "English and Writing": {"_aliases": ["Grammar", "ESL"]},
                    "East Asian Languages": {"_aliases": ["Japanese", "Mandarin", "Korean"]},
                    "European Languages": {"_aliases": ["Spanish", "French", "German"]},
                    "Linguistics": {"_aliases": ["Phonetics", "Etymology"]},
                },
            },
            "Self Improvement": {
                "_aliases": ["SelfImprovement", "Education/SelfImprovement", "PersonalDevelopment"],
                "children": {
                    "Productivity": {"_aliases": ["Education/SelfImprovement/Productivity", "TimeManagement", "PKM"]},
                    "Mindset": {"_aliases": ["Education/SelfImprovement/Mindset", "Habits"]},
                    "Communication": {"_aliases": ["Education/SelfImprovement/Communication", "PublicSpeaking"]},
                },
            },
            "Academic Research": {
                "_aliases": ["AcademicResearch", "Education/AcademicResearch"],
                "children": {
                    "Research Methods": {"_aliases": ["PeerReview", "AcademicWriting"]},
                    "University Lectures": {"_aliases": ["OpenCourseWare"]},
                },
            },
            "Tutorials and How-To": {
                "_id_slug": "tutorial-and-how-to",
                "_aliases": ["TutorialAndHowTo", "Education/TutorialAndHowTo", "HowTo"],
                "children": {
                    "Software Tutorials": {"_aliases": ["ToolGuides"]},
                    "Life Hacks": {"_aliases": ["PracticalSkills"]},
                },
            },
            "STEM Education": {
                "_aliases": ["STEM"],
                "children": {
                    "Science Explainers": {"_aliases": ["PopSci"]},
                    "Math Explainers": {"_aliases": ["VisualMath"]},
                },
            },
        },
    },
    "Business and Finance": {
        "_id_slug": "business-and-finance",
        "_aliases": ["Business"],
        "_description": "Entrepreneurship, investing, economics, management, and corporate strategy.",
        "children": {
            "Entrepreneurship": {
                "_aliases": ["Business/Entrepreneurship"],
                "children": {
                    "Startups": {"_aliases": ["Business/Entrepreneurship/Startups", "Founders"]},
                    "Venture Capital": {"_aliases": ["VentureCapital", "Business/Entrepreneurship/VentureCapital"]},
                    "Fundraising": {"_aliases": ["Business/Entrepreneurship/Fundraising", "Pitching"]},
                    "Bootstrapping": {"_aliases": ["IndieHacking", "Solopreneur"]},
                },
            },
            "Finance": {
                "_aliases": ["Business/Finance"],
                "children": {
                    "Investing": {"_aliases": ["Business/Finance/Investing", "PortfolioManagement"]},
                    "Personal Finance": {"_aliases": ["PersonalFinance", "Business/Finance/PersonalFinance", "Budgeting"]},
                    "Cryptocurrency": {"_aliases": ["Business/Finance/Cryptocurrency", "Bitcoin", "CryptoTrading"]},
                    "Stock Market": {"_aliases": ["StockMarket", "Business/Finance/StockMarket", "Equities"]},
                    "Real Estate Investing": {"_aliases": ["RealEstate"]},
                },
            },
            "Marketing": {
                "_aliases": ["Business/Marketing"],
                "children": {
                    "Social Media Marketing": {"_id_slug": "social-media", "_aliases": ["SocialMedia", "Business/Marketing/SocialMedia"]},
                    "SEO": {"_aliases": ["Business/Marketing/SEO", "SearchEngineOptimization"]},
                    "Content Marketing": {"_aliases": ["ContentMarketing", "Business/Marketing/ContentMarketing", "Copywriting"]},
                    "Branding and Ads": {"_aliases": ["BrandStrategy", "PaidAds"]},
                },
            },
            "Economics": {
                "_aliases": ["Business/Economics"],
                "children": {
                    "Macroeconomics": {"_aliases": ["Business/Economics/Macroeconomics", "MonetaryPolicy"]},
                    "Microeconomics": {"_aliases": ["Business/Economics/Microeconomics", "MarketDynamics"]},
                    "Global Trade": {"_aliases": ["SupplyChain", "Geoeconomics"]},
                },
            },
            "Management and Strategy": {
                "_id_slug": "strategy",
                "_aliases": ["Strategy", "Business/Strategy"],
                "children": {
                    "Corporate Strategy": {"_aliases": ["BusinessCaseStudies"]},
                    "Leadership": {"_aliases": ["Business/Leadership", "ExecutiveCoaching"]},
                    "Product Management": {"_aliases": ["ProductManagement", "Business/ProductManagement"]},
                    "Human Resources": {"_aliases": ["HumanResources", "Business/HumanResources", "Recruiting"]},
                },
            },
            "Careers and Workplace": {
                "_aliases": ["Careers"],
                "children": {
                    "Job Interviews": {"_aliases": ["ResumeTips", "CareerAdvice"]},
                    "Remote Work": {"_aliases": ["FutureOfWork"]},
                },
            },
        },
    },
}
