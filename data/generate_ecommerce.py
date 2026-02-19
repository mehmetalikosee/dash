"""Generate a full fake e-commerce environment: 250 products, 50 customers, 200 orders.

Usage:
    python -m data.generate_ecommerce
"""

from __future__ import annotations

import asyncio
import hashlib
import random
import uuid
from datetime import datetime, timedelta, timezone

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.repository.models import (
    Base,
    Customer,
    Order,
    OrderItem,
    Payment,
    Product,
    Return,
    Shipping,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

random.seed(42)

# ─────────────────────── PRODUCT CATALOG ────────────────────────

CATEGORIES = {
    "Electronics": {
        "Laptops": [
            ("ProBook Ultra 15", "High-performance laptop with 15.6\" 4K OLED display, ideal for professionals and creators", "TechNova", 1299.99, 4.5, ["Space Gray", "Silver", "Midnight Blue"], ["Aluminum", "Carbon Fiber"], [], 4.2, "lbs", 14.1, 9.7, 0.7),
            ("SwiftAir 13", "Ultra-lightweight 13\" laptop weighing just 2.1 lbs, perfect for travel", "TechNova", 999.99, 849.99, ["Rose Gold", "Silver", "Graphite"], ["Magnesium Alloy"], [], 2.1, "lbs", 11.9, 8.4, 0.6),
            ("GameForce RTX", "Gaming powerhouse with RTX 4070, 16GB RAM, 144Hz display", "PowerEdge", 1799.99, None, ["Black", "Red Accent", "White"], ["Plastic", "Aluminum"], [], 5.5, "lbs", 15.7, 10.3, 1.0),
            ("EduBook 14", "Affordable student laptop with all-day battery life", "LearnTech", 449.99, 399.99, ["Blue", "Silver", "Pink"], ["Plastic"], [], 3.1, "lbs", 12.8, 8.9, 0.8),
            ("StudioPro 16", "Creative workstation with M3 chip, 32GB unified memory", "TechNova", 2499.99, None, ["Space Black", "Silver"], ["Aluminum"], [], 4.7, "lbs", 14.0, 9.8, 0.7),
            ("BusinessElite X1", "Enterprise-grade laptop with built-in LTE, fingerprint reader", "CorpTech", 1599.99, None, ["Black", "Dark Gray"], ["Carbon Fiber", "Magnesium"], [], 3.0, "lbs", 13.5, 9.1, 0.7),
        ],
        "Smartphones": [
            ("Galaxy Ultra S25", "Flagship smartphone with 200MP camera, titanium frame", "Samsung", 1199.99, None, ["Titanium Black", "Titanium Blue", "Titanium Gray", "Titanium Violet"], ["Titanium", "Gorilla Glass"], [], 0.47, "lbs", 6.4, 3.1, 0.3),
            ("iPhone Pro Max 16", "Premium smartphone with A19 chip, 48MP ProRAW camera", "Apple", 1299.99, None, ["Natural Titanium", "White Titanium", "Black Titanium", "Desert Titanium"], ["Titanium", "Ceramic Shield"], [], 0.49, "lbs", 6.3, 3.1, 0.3),
            ("Pixel Pro 10", "AI-powered phone with best-in-class computational photography", "Google", 999.99, 899.99, ["Obsidian", "Porcelain", "Bay", "Rose Quartz"], ["Aluminum", "Gorilla Glass"], [], 0.44, "lbs", 6.1, 2.9, 0.3),
            ("OnePlus Nord CE4", "Mid-range champion with flagship features at half the price", "OnePlus", 399.99, 349.99, ["Celadon Marble", "Dark Chrome", "Lava Red"], ["Glass", "Plastic Frame"], [], 0.41, "lbs", 6.3, 2.9, 0.3),
            ("Budget Smart A15", "Affordable smartphone with 3-day battery life", "BudgetTech", 179.99, 149.99, ["Black", "Blue", "Green"], ["Plastic", "Glass"], [], 0.39, "lbs", 6.5, 3.0, 0.35),
        ],
        "Headphones": [
            ("AirPods Pro Max", "Over-ear headphones with spatial audio and adaptive EQ", "Apple", 549.99, None, ["Space Black", "Silver", "Blue", "Orange", "Starlight"], ["Aluminum", "Stainless Steel"], [], 0.81, "lbs", 7.4, 6.6, 3.3),
            ("WH-1000XM6", "Industry-leading noise cancellation, 40-hour battery", "Sony", 349.99, 299.99, ["Black", "Silver", "Midnight Blue"], ["Plastic", "Leather Cushions"], [], 0.55, "lbs", 7.3, 5.0, 3.0),
            ("QuietComfort Ultra", "Premium ANC headphones with immersive audio", "Bose", 429.99, None, ["Black", "White Smoke", "Sandstone"], ["Protein Leather", "Nylon"], [], 0.56, "lbs", 7.7, 6.0, 2.3),
            ("Momentum 5", "Audiophile-grade wireless headphones with 60-hour battery", "Sennheiser", 399.99, 359.99, ["Black", "Graphite", "White"], ["Genuine Leather", "Aluminum"], [], 0.62, "lbs", 7.9, 5.5, 3.5),
            ("FreeBuds Pro 4", "True wireless earbuds with intelligent ANC", "Huawei", 199.99, 169.99, ["Ceramic White", "Silver Blue", "Black"], ["Ceramic", "Silicone Tips"], [], 0.13, "lbs", 2.6, 2.4, 1.0),
            ("Gaming Headset Pro", "7.1 surround sound, retractable mic, RGB lighting", "HyperX", 129.99, 99.99, ["Black/Red", "White", "Black/Green"], ["Plastic", "Memory Foam", "Steel Frame"], [], 0.73, "lbs", 8.0, 7.0, 4.0),
        ],
        "Tablets": [
            ("iPad Pro 13 M4", "Professional tablet with M4 chip, Liquid Retina XDR", "Apple", 1299.99, None, ["Space Black", "Silver"], ["Aluminum", "Glass"], [], 1.28, "lbs", 11.1, 8.5, 0.2),
            ("Galaxy Tab S10 Ultra", "14.6\" AMOLED tablet for productivity and creativity", "Samsung", 1199.99, 1099.99, ["Graphite", "Platinum Silver"], ["Armor Aluminum", "Glass"], [], 1.55, "lbs", 13.2, 8.2, 0.2),
            ("Surface Pro 10", "2-in-1 tablet-laptop hybrid with Snapdragon X", "Microsoft", 999.99, None, ["Platinum", "Black", "Sapphire", "Dune"], ["Magnesium", "Gorilla Glass"], [], 1.97, "lbs", 11.3, 8.2, 0.4),
            ("Fire HD 10 Kids", "Kid-friendly tablet with parental controls, 2-year warranty", "Amazon", 149.99, 119.99, ["Blue", "Purple", "Red", "Green"], ["Plastic", "Rubber Bumper"], [], 1.03, "lbs", 9.7, 6.5, 0.4),
        ],
        "Cameras": [
            ("Alpha 7 V", "Full-frame mirrorless with 8K video and AI autofocus", "Sony", 2799.99, None, ["Black"], ["Magnesium Alloy", "Polycarbonate"], [], 1.6, "lbs", 5.2, 3.8, 2.9),
            ("EOS R6 Mark III", "Hybrid mirrorless for photo and video creators", "Canon", 2499.99, None, ["Black"], ["Magnesium Alloy", "Polycarbonate"], [], 1.5, "lbs", 5.4, 3.9, 3.5),
            ("Instax Mini 12", "Instant camera for fun, retro-style prints", "Fujifilm", 79.99, 69.99, ["Blossom Pink", "Mint Green", "Lilac Purple", "Pastel Blue", "Clay White"], ["Plastic"], [], 0.6, "lbs", 4.6, 2.6, 2.3),
            ("GoPro Hero 13", "Waterproof action camera with HyperSmooth 7.0", "GoPro", 399.99, 349.99, ["Black"], ["Polycarbonate", "Rubber", "Gorilla Glass"], [], 0.35, "lbs", 2.8, 2.0, 1.4),
            ("DJI Mini 4 Pro", "Sub-250g camera drone with 4K/100fps, obstacle sensing", "DJI", 759.99, None, ["Gray"], ["Plastic", "Carbon Fiber Props"], [], 0.55, "lbs", 5.8, 3.3, 2.2),
        ],
        "Accessories": [
            ("MagSafe Battery Pack Pro", "Wireless portable charger 10000mAh, snap-on", "Apple", 99.99, None, ["White"], ["Polycarbonate", "Silicone"], [], 0.33, "lbs", 3.8, 2.9, 0.5),
            ("USB-C Hub 11-in-1", "All-in-one docking station with dual HDMI, ethernet", "Anker", 69.99, 54.99, ["Space Gray", "Silver"], ["Aluminum"], [], 0.35, "lbs", 4.7, 2.1, 0.6),
            ("Wireless Charging Pad", "15W fast Qi2 wireless charger with LED indicator", "Belkin", 39.99, 29.99, ["Black", "White"], ["Aluminum", "Silicone"], [], 0.22, "lbs", 3.5, 3.5, 0.3),
            ("Mechanical Keyboard TKL", "Hot-swappable switches, PBT keycaps, RGB", "Keychron", 89.99, None, ["Black", "White", "Navy Blue"], ["Aluminum Frame", "PBT Plastic"], [], 1.8, "lbs", 14.3, 5.0, 1.5),
            ("Ergonomic Mouse Pro", "Vertical design, 4000DPI, Bluetooth multi-device", "Logitech", 79.99, 69.99, ["Graphite", "Pale Gray", "Rose"], ["Recycled Plastic"], [], 0.28, "lbs", 4.5, 3.0, 2.8),
            ("4K Webcam Ultra", "AI-powered framing, dual mics, 4K30 streaming", "Elgato", 199.99, 179.99, ["Black"], ["Aluminum", "Glass Lens"], [], 0.33, "lbs", 3.5, 1.5, 1.5),
            ("Smart Watch Ultra 3", "Rugged smartwatch with GPS, 72-hour battery, dive-ready", "Apple", 799.99, None, ["Natural Titanium", "Black Titanium"], ["Titanium", "Sapphire Glass"], ["49mm"], 0.13, "lbs", 1.9, 1.7, 0.6),
            ("Portable SSD 4TB", "Thunderbolt 4, 4000MB/s read, IP68 water resistant", "Samsung", 349.99, 299.99, ["Black", "Blue", "Red"], ["Aluminum", "Rubber Sleeve"], [], 0.14, "lbs", 3.1, 2.2, 0.4),
        ],
    },
    "Clothing": {
        "T-Shirts": [
            ("Classic Crew Tee", "Everyday essential soft cotton t-shirt", "BasicWear", 24.99, 19.99, ["White", "Black", "Navy", "Heather Gray", "Forest Green", "Burgundy"], ["100% Cotton"], ["XS", "S", "M", "L", "XL", "XXL"], 0.35, "lbs", None, None, None),
            ("Performance Dry-Fit", "Moisture-wicking athletic tee for workouts", "AthletePro", 34.99, None, ["Black", "Royal Blue", "Neon Green", "Red", "White"], ["92% Polyester, 8% Spandex"], ["S", "M", "L", "XL", "XXL"], 0.25, "lbs", None, None, None),
            ("Graphic Vintage Tee", "Retro-inspired graphic print on washed cotton", "UrbanEdge", 29.99, 24.99, ["Washed Black", "Stone", "Dusty Rose", "Faded Blue"], ["100% Ring-Spun Cotton"], ["S", "M", "L", "XL"], 0.3, "lbs", None, None, None),
            ("Organic Hemp Blend", "Eco-friendly tee made from organic hemp and cotton", "EcoThread", 39.99, None, ["Natural", "Sage", "Clay", "Indigo"], ["55% Hemp, 45% Organic Cotton"], ["XS", "S", "M", "L", "XL"], 0.3, "lbs", None, None, None),
            ("Oversized Drop Shoulder", "Trendy relaxed-fit tee with dropped shoulders", "StreetCo", 32.99, 27.99, ["Black", "White", "Beige", "Lavender", "Moss"], ["Cotton Jersey"], ["S", "M", "L", "XL"], 0.35, "lbs", None, None, None),
        ],
        "Jeans": [
            ("Slim Fit Selvedge", "Premium Japanese selvedge denim, slim cut", "DenimCraft", 129.99, None, ["Raw Indigo", "Black", "Medium Wash"], ["100% Selvedge Denim (14oz)"], ["28", "30", "32", "34", "36", "38"], 1.8, "lbs", None, None, None),
            ("Relaxed Straight Leg", "Comfortable everyday jeans with stretch", "BasicWear", 59.99, 49.99, ["Blue", "Dark Rinse", "Light Wash", "Black"], ["98% Cotton, 2% Elastane"], ["28", "30", "32", "34", "36", "38", "40"], 1.5, "lbs", None, None, None),
            ("High-Rise Skinny", "Figure-hugging skinny jean with high waist", "UrbanEdge", 79.99, 64.99, ["Jet Black", "Dark Blue", "Medium Blue", "White"], ["92% Cotton, 6% Polyester, 2% Elastane"], ["24", "26", "28", "30", "32", "34"], 1.3, "lbs", None, None, None),
            ("Bootcut Classic", "Timeless bootcut silhouette with room at the hem", "DenimCraft", 89.99, None, ["Vintage Wash", "Dark Indigo", "Black Stone"], ["100% Cotton Denim (12oz)"], ["28", "30", "32", "34", "36"], 1.6, "lbs", None, None, None),
            ("Cargo Wide Leg", "Utility-inspired wide leg with cargo pockets", "StreetCo", 74.99, 59.99, ["Olive", "Khaki", "Black", "Washed Gray"], ["Cotton Twill"], ["28", "30", "32", "34", "36"], 1.7, "lbs", None, None, None),
        ],
        "Jackets": [
            ("Puffer Down 800-Fill", "Ultra-warm 800-fill goose down puffer jacket", "NorthTrail", 249.99, 199.99, ["Black", "Navy", "Olive", "Burgundy"], ["Nylon Shell", "800-Fill Goose Down"], ["S", "M", "L", "XL", "XXL"], 1.5, "lbs", None, None, None),
            ("Classic Leather Biker", "Genuine lambskin leather motorcycle jacket", "Heritage", 399.99, None, ["Black", "Brown", "Cognac"], ["Genuine Lambskin Leather", "Polyester Lining"], ["XS", "S", "M", "L", "XL"], 3.5, "lbs", None, None, None),
            ("Waterproof Shell 3L", "3-layer waterproof breathable hardshell for alpine use", "NorthTrail", 349.99, 279.99, ["Storm Blue", "Black", "Orange", "Forest"], ["3-Layer Gore-Tex"], ["S", "M", "L", "XL", "XXL"], 1.1, "lbs", None, None, None),
            ("Denim Trucker Jacket", "Classic trucker jacket in washed denim", "DenimCraft", 119.99, 99.99, ["Medium Wash", "Dark Indigo", "Black", "Light Vintage"], ["100% Cotton Denim"], ["S", "M", "L", "XL", "XXL"], 2.0, "lbs", None, None, None),
            ("Blazer Slim Fit", "Tailored slim-fit blazer for office or events", "SartorialCo", 179.99, 149.99, ["Charcoal", "Navy", "Black", "Light Gray"], ["Wool Blend"], ["36R", "38R", "40R", "42R", "44R"], 1.8, "lbs", None, None, None),
        ],
        "Dresses": [
            ("Floral Midi Wrap", "Flattering wrap dress with botanical print", "FloralBloom", 89.99, 69.99, ["Blue Floral", "Pink Garden", "Green Meadow", "Black Blossom"], ["100% Viscose"], ["XS", "S", "M", "L", "XL"], 0.6, "lbs", None, None, None),
            ("Little Black Dress", "Timeless LBD with figure-flattering seaming", "SartorialCo", 129.99, None, ["Black"], ["Stretch Crepe"], ["0", "2", "4", "6", "8", "10", "12"], 0.5, "lbs", None, None, None),
            ("Summer Maxi Linen", "Breezy floor-length linen dress for warm days", "EcoThread", 109.99, 89.99, ["White", "Sand", "Sky Blue", "Terracotta"], ["100% Linen"], ["XS", "S", "M", "L", "XL"], 0.7, "lbs", None, None, None),
            ("Cocktail Sequin Mini", "Sparkly sequin mini dress for nights out", "GlamourHouse", 159.99, None, ["Gold", "Silver", "Black", "Rose Gold"], ["Sequin on Mesh", "Polyester Lining"], ["XS", "S", "M", "L"], 0.8, "lbs", None, None, None),
        ],
        "Shoes": [
            ("Classic Leather Sneaker", "Minimalist white leather sneaker, rubber sole", "SoleCraft", 119.99, 99.99, ["White", "White/Navy", "White/Black", "All Black"], ["Full-Grain Leather", "Rubber Sole"], ["7", "8", "9", "10", "11", "12", "13"], 1.8, "lbs", 12.0, 4.5, 5.0),
            ("Trail Runner GTX", "Waterproof trail running shoe with Vibram outsole", "NorthTrail", 149.99, None, ["Black/Lime", "Gray/Blue", "Red/Black"], ["Mesh", "Gore-Tex Lining", "Vibram Rubber"], ["7", "8", "9", "10", "11", "12"], 1.6, "lbs", 12.0, 4.5, 5.0),
            ("Stiletto Pump 100mm", "Classic pointed-toe stiletto in patent leather", "GlamourHouse", 189.99, 159.99, ["Black Patent", "Nude", "Red", "Navy"], ["Patent Leather", "Leather Sole"], ["5", "6", "7", "8", "9", "10"], 1.0, "lbs", 10.0, 3.5, 4.5),
            ("Chelsea Boot", "Timeless leather Chelsea boot with elastic gusset", "Heritage", 199.99, None, ["Black", "Brown", "Tan", "Burgundy"], ["Full-Grain Leather", "Rubber Sole"], ["7", "8", "9", "10", "11", "12", "13"], 2.5, "lbs", 12.0, 5.0, 6.0),
            ("Comfort Slip-On Loafer", "Memory foam insole, office-ready casual loafer", "SoleCraft", 89.99, 74.99, ["Black", "Brown", "Navy", "Taupe"], ["Suede", "Memory Foam Insole"], ["7", "8", "9", "10", "11", "12"], 1.3, "lbs", 11.5, 4.0, 4.5),
            ("Running Ultraboost 24", "Responsive Boost midsole, Primeknit upper", "AthletePro", 179.99, 149.99, ["Core Black", "Cloud White", "Solar Red", "Navy"], ["Primeknit Textile", "Boost Foam", "Continental Rubber"], ["7", "8", "9", "10", "11", "12", "13"], 1.4, "lbs", 12.0, 4.5, 5.0),
        ],
    },
    "Home & Kitchen": {
        "Furniture": [
            ("Ergonomic Office Chair", "Adjustable lumbar, mesh back, 4D armrests", "ComfortZone", 599.99, 499.99, ["Black", "Gray", "White/Gray"], ["Mesh", "Nylon Base", "Foam Seat"], [], 35.0, "lbs", 28.0, 28.0, 48.0),
            ("Standing Desk 60\"", "Electric sit-stand desk, dual motor, memory presets", "WorkFlow", 649.99, 549.99, ["Walnut Top/Black Frame", "White Top/White Frame", "Bamboo/Black"], ["Bamboo/MDF Top", "Steel Frame"], [], 75.0, "lbs", 60.0, 30.0, 50.0),
            ("Sectional Sofa L-Shape", "Modular 3-piece sectional with chaise lounge", "CasaLiving", 1899.99, 1599.99, ["Charcoal Gray", "Cream", "Navy Blue", "Forest Green"], ["Performance Fabric", "Solid Wood Frame"], [], 180.0, "lbs", 110.0, 80.0, 35.0),
            ("Bookshelf 5-Tier", "Industrial-style open bookshelf, metal and wood", "WorkFlow", 199.99, 169.99, ["Rustic Brown/Black", "White/Gold", "Natural Oak/Black"], ["Engineered Wood", "Steel Frame"], [], 45.0, "lbs", 31.5, 11.8, 60.2),
            ("Memory Foam Mattress Queen", "12\" hybrid mattress with cooling gel memory foam", "DreamRest", 799.99, 649.99, ["White"], ["Gel Memory Foam", "Pocket Springs", "CertiPUR-US Foam"], ["Twin", "Full", "Queen", "King", "Cal King"], 70.0, "lbs", 80.0, 60.0, 12.0),
        ],
        "Kitchen Appliances": [
            ("Smart Air Fryer XL 6Qt", "Wi-Fi enabled air fryer with 12 preset functions", "ChefMate", 129.99, 99.99, ["Black", "Stainless Steel", "White"], ["Stainless Steel", "BPA-Free Plastic"], [], 12.5, "lbs", 14.0, 11.5, 13.2),
            ("Espresso Machine Pro", "15-bar pump, built-in grinder, milk frother", "BrewMaster", 549.99, 449.99, ["Brushed Steel", "Matte Black", "Cream"], ["Stainless Steel", "Die-Cast Metal"], [], 18.0, "lbs", 14.0, 10.5, 16.0),
            ("Stand Mixer 7Qt", "600W motor, planetary mixing, 15 speeds", "ChefMate", 399.99, 349.99, ["Empire Red", "Matte Black", "Silver", "Blue Velvet", "Pistachio"], ["Die-Cast Metal", "Stainless Steel Bowl"], [], 26.0, "lbs", 14.3, 8.7, 14.0),
            ("Blender Pro 1500W", "Professional-grade blender with Tritan pitcher", "BlendForce", 199.99, 159.99, ["Black", "Silver", "Red"], ["Tritan Plastic", "Stainless Steel Blades"], [], 8.5, "lbs", 8.0, 7.0, 17.0),
            ("Smart Toaster Oven", "Convection oven with 13 functions, touchscreen", "ChefMate", 249.99, 199.99, ["Stainless Steel", "Matte Black"], ["Stainless Steel", "Tempered Glass"], [], 22.0, "lbs", 20.0, 15.0, 11.0),
        ],
        "Cookware": [
            ("Cast Iron Skillet 12\"", "Pre-seasoned cast iron, oven-safe to 500°F", "IronForge", 49.99, 39.99, ["Black"], ["Cast Iron"], [], 8.0, "lbs", 12.7, 12.7, 2.4),
            ("Non-Stick Pan Set 10pc", "PFOA-free ceramic coating, dishwasher safe", "ChefMate", 149.99, 119.99, ["Gray", "Teal", "Cream"], ["Hard-Anodized Aluminum", "Ceramic Coating"], [], 15.0, "lbs", 20.0, 12.0, 10.0),
            ("Stainless Steel Pot Set 8pc", "Tri-ply stainless with tempered glass lids", "IronForge", 279.99, 229.99, ["Stainless Steel"], ["18/10 Stainless Steel", "Aluminum Core"], [], 22.0, "lbs", 22.0, 14.0, 12.0),
            ("Dutch Oven 6Qt Enameled", "Heavy-duty enameled cast iron, oven-safe", "IronForge", 89.99, 74.99, ["Cherry Red", "Ocean Blue", "Matte Black", "White", "Sage Green"], ["Enameled Cast Iron"], [], 12.5, "lbs", 12.0, 10.5, 6.0),
            ("Knife Set 15pc Block", "German stainless steel, full-tang, walnut block", "BladeSmith", 199.99, 169.99, ["Silver/Walnut"], ["High-Carbon German Stainless Steel", "Pakkawood Handle"], [], 10.0, "lbs", 14.0, 6.0, 9.0),
        ],
        "Bedding": [
            ("Egyptian Cotton Sheet Set", "1000 thread count, sateen weave", "DreamRest", 149.99, 119.99, ["White", "Ivory", "Silver", "Navy", "Sage"], ["100% Egyptian Cotton"], ["Twin", "Full", "Queen", "King", "Cal King"], 4.0, "lbs", 14.0, 12.0, 3.0),
            ("Down Alternative Comforter", "Hypoallergenic all-season comforter", "DreamRest", 89.99, 69.99, ["White", "Gray", "Navy", "Blush"], ["Microfiber Shell", "Down Alternative Fill"], ["Twin", "Full/Queen", "King"], 5.5, "lbs", 15.0, 13.0, 5.0),
            ("Weighted Blanket 20lbs", "Glass bead filling, removable minky cover", "DreamRest", 79.99, 59.99, ["Gray", "Navy", "Charcoal", "Ivory"], ["Cotton Inner", "Minky Polyester Cover"], ["15lbs", "20lbs", "25lbs"], 20.0, "lbs", 60.0, 80.0, 2.0),
            ("Memory Foam Pillow 2-Pack", "Shredded memory foam, adjustable loft", "DreamRest", 59.99, 49.99, ["White"], ["Shredded Memory Foam", "Bamboo-Derived Cover"], ["Standard", "Queen", "King"], 3.0, "lbs", 20.0, 14.0, 5.0),
        ],
    },
    "Sports & Outdoors": {
        "Fitness": [
            ("Adjustable Dumbbells 52.5lb", "5-52.5lb per hand, replaces 15 sets", "IronGrip", 349.99, 299.99, ["Black/Red", "Black/Silver"], ["Steel", "Nylon Cradle"], [], 52.5, "lbs", 16.9, 8.3, 9.0),
            ("Yoga Mat Premium 6mm", "Non-slip TPE, alignment lines, carry strap", "ZenFlex", 49.99, 39.99, ["Purple", "Teal", "Gray", "Black", "Rose", "Blue"], ["TPE (Non-Toxic)"], [], 2.5, "lbs", 72.0, 26.0, 0.24),
            ("Resistance Bands Set 5pc", "Latex-free TPE bands with handles and door anchor", "IronGrip", 34.99, 29.99, ["Multi-Color Set"], ["TPE (Thermoplastic Elastomer)"], [], 1.5, "lbs", 12.0, 6.0, 4.0),
            ("Smart Jump Rope", "Digital counter, adjustable length, ball bearing", "IronGrip", 29.99, 24.99, ["Black", "Blue", "Red"], ["PVC Cord", "Aluminum Handles"], [], 0.5, "lbs", 10.0, 4.0, 2.0),
            ("Foam Roller 18\"", "High-density EVA foam, textured surface", "ZenFlex", 24.99, 19.99, ["Black", "Blue", "Orange"], ["EVA Foam"], [], 1.2, "lbs", 18.0, 5.5, 5.5),
        ],
        "Outdoor Gear": [
            ("Hiking Backpack 50L", "Adjustable torso, rain cover, hydration compatible", "TrailBlazer", 159.99, 129.99, ["Forest Green", "Navy", "Charcoal", "Orange"], ["Ripstop Nylon", "YKK Zippers"], [], 3.5, "lbs", 28.0, 13.0, 10.0),
            ("2-Person Camping Tent", "3-season, freestanding, 5-minute setup", "TrailBlazer", 199.99, 169.99, ["Green/Gray", "Blue/Gray", "Orange/Gray"], ["Polyester Fly", "Mesh Body", "Aluminum Poles"], [], 5.5, "lbs", 7.0, 7.0, 20.0),
            ("Insulated Water Bottle 32oz", "Triple-wall vacuum, keeps cold 36hrs/hot 18hrs", "HydroTrail", 34.99, 29.99, ["Matte Black", "Pacific Blue", "Alpine Green", "Stone", "Flamingo"], ["18/8 Stainless Steel"], [], 0.9, "lbs", 10.5, 3.5, 3.5),
            ("Camping Hammock Double", "Lightweight parachute nylon, holds 500lbs", "TrailBlazer", 39.99, 29.99, ["Navy/Sky Blue", "Green/Brown", "Gray/Orange", "Rainbow"], ["Parachute Nylon"], [], 1.3, "lbs", 8.0, 5.0, 4.0),
            ("LED Headlamp 1000 Lumen", "USB-C rechargeable, red light mode, IPX6", "TrailBlazer", 39.99, 34.99, ["Black", "Orange"], ["Polycarbonate", "Silicone Band"], [], 0.3, "lbs", 3.0, 2.0, 1.5),
        ],
        "Cycling": [
            ("Road Bike Carbon 105", "Full carbon frame, Shimano 105 groupset", "VeloForce", 2199.99, None, ["Matte Black", "Red/White", "Blue Pearl"], ["Carbon Fiber Frame", "Aluminum Wheels"], ["50cm", "52cm", "54cm", "56cm", "58cm"], 18.5, "lbs", 68.0, 16.0, 40.0),
            ("Bike Helmet MIPS", "MIPS safety system, 16 vents, removable visor", "VeloForce", 89.99, 74.99, ["Matte Black", "White", "Red", "Blue"], ["EPS Foam", "Polycarbonate Shell"], ["S", "M", "L"], 0.65, "lbs", 9.5, 7.5, 5.5),
            ("Cycling Shorts Padded", "Gel chamois, compression fit, UPF 50+", "AthletePro", 69.99, 54.99, ["Black", "Navy", "Black/Red"], ["80% Nylon, 20% Spandex", "Gel Chamois Pad"], ["S", "M", "L", "XL", "XXL"], 0.4, "lbs", None, None, None),
            ("Bike Lock U-Lock Heavy", "16mm hardened steel, anti-drill cylinder", "VeloForce", 59.99, 49.99, ["Black", "Orange"], ["Hardened Steel", "Vinyl Coating"], [], 3.2, "lbs", 9.0, 5.0, 1.0),
        ],
    },
    "Beauty & Personal Care": {
        "Skincare": [
            ("Vitamin C Brightening Serum", "20% L-Ascorbic Acid, hyaluronic acid, vitamin E", "GlowLab", 39.99, 34.99, [], ["L-Ascorbic Acid", "Hyaluronic Acid", "Vitamin E"], ["30ml", "60ml"], 0.2, "lbs", 1.2, 1.2, 4.5),
            ("Retinol Night Cream", "0.5% encapsulated retinol with peptides", "GlowLab", 54.99, None, [], ["Retinol", "Peptides", "Squalane"], ["50ml"], 0.35, "lbs", 2.5, 2.5, 3.0),
            ("SPF 50 Daily Sunscreen", "Lightweight, invisible finish, reef-safe", "SunShield", 24.99, 19.99, [], ["Zinc Oxide", "Niacinamide", "Aloe Vera"], ["50ml", "100ml"], 0.25, "lbs", 1.5, 1.5, 6.0),
            ("Hyaluronic Acid Moisturizer", "Multi-weight HA complex, 72-hour hydration", "GlowLab", 44.99, 39.99, [], ["Hyaluronic Acid", "Ceramides", "Squalane"], ["50ml", "100ml"], 0.3, "lbs", 2.5, 2.5, 3.0),
            ("Gentle Foaming Cleanser", "pH-balanced, soap-free, for all skin types", "GlowLab", 18.99, 14.99, [], ["Glycerin", "Ceramides", "Green Tea Extract"], ["150ml", "250ml"], 0.4, "lbs", 2.0, 2.0, 7.0),
        ],
        "Hair Care": [
            ("Repair Shampoo & Conditioner Set", "Keratin protein complex for damaged hair", "SilkStrand", 34.99, 29.99, [], ["Keratin", "Argan Oil", "Biotin"], ["300ml Set", "500ml Set"], 1.2, "lbs", 3.0, 3.0, 8.0),
            ("Heat Protectant Spray", "Up to 450°F protection, adds shine, reduces frizz", "SilkStrand", 19.99, 16.99, [], ["Argan Oil", "Silk Proteins", "Vitamin B5"], ["200ml"], 0.4, "lbs", 2.0, 2.0, 8.0),
            ("Hair Dryer Ionic 1875W", "Professional ionic dryer, 3 heat/2 speed settings", "StylePro", 79.99, 64.99, ["Black", "Rose Gold", "White"], ["Tourmaline Ceramic"], [], 1.5, "lbs", 10.5, 4.5, 5.0),
            ("Curling Iron 1.25\"", "Ceramic tourmaline barrel, adjustable temp 250-430°F", "StylePro", 39.99, 34.99, ["Black/Gold", "Pink"], ["Ceramic Tourmaline"], [], 0.9, "lbs", 14.0, 2.0, 2.0),
        ],
        "Fragrances": [
            ("Midnight Oud EDP", "Luxury unisex fragrance: oud, amber, sandalwood", "NoirParfum", 129.99, None, [], ["Oud", "Amber", "Sandalwood", "Vanilla"], ["50ml", "100ml"], 0.5, "lbs", 2.5, 2.5, 5.0),
            ("Fresh Citrus EDT", "Light everyday scent: bergamot, lemon, white musk", "AquaScent", 59.99, 49.99, [], ["Bergamot", "Lemon", "White Musk", "Cedar"], ["50ml", "100ml"], 0.4, "lbs", 2.0, 2.0, 4.5),
            ("Rose Garden EDP", "Romantic floral: Bulgarian rose, peony, musk", "FloralBloom", 89.99, 79.99, [], ["Bulgarian Rose", "Peony", "White Musk", "Amber"], ["30ml", "50ml", "100ml"], 0.45, "lbs", 2.0, 2.0, 5.0),
        ],
    },
    "Books & Media": {
        "Books": [
            ("The Art of AI Engineering", "Comprehensive guide to building production AI systems", "TechPress", 49.99, 39.99, [], ["Paper"], [], 1.5, "lbs", 9.0, 6.0, 1.2),
            ("Python Mastery 4th Ed", "Advanced Python programming patterns and best practices", "CodeBooks", 54.99, 44.99, [], ["Paper"], [], 2.0, "lbs", 9.5, 7.0, 1.5),
            ("Clean Architecture", "Building maintainable, scalable software systems", "TechPress", 39.99, 34.99, [], ["Paper"], [], 1.2, "lbs", 9.0, 6.0, 1.0),
            ("Designing Data-Intensive Apps", "The big ideas behind reliable, scalable systems", "TechPress", 44.99, None, [], ["Paper"], [], 1.8, "lbs", 9.5, 7.0, 1.3),
            ("The Startup Playbook", "Lessons from building 10 billion-dollar companies", "BizBooks", 29.99, 24.99, [], ["Paper"], [], 0.9, "lbs", 8.5, 5.5, 0.8),
            ("Mindful Living Guide", "Practical mindfulness for the modern world", "WellPress", 19.99, 16.99, [], ["Paper"], [], 0.7, "lbs", 8.0, 5.0, 0.6),
        ],
        "E-Readers": [
            ("Kindle Paperwhite Signature", "6.8\" 300ppi, waterproof, wireless charging", "Amazon", 189.99, 169.99, ["Black", "Agave Green", "Denim Blue"], ["Plastic", "Glass"], [], 0.46, "lbs", 6.9, 4.9, 0.3),
            ("Kobo Libra Colour", "7\" color e-ink, waterproof, stylus compatible", "Rakuten", 219.99, None, ["Black", "White"], ["Plastic", "E-Ink Carta"], [], 0.48, "lbs", 6.3, 5.7, 0.3),
        ],
    },
    "Toys & Games": {
        "Board Games": [
            ("Strategy Quest Deluxe", "Epic 2-5 player strategy game, 90-120 min sessions", "GameForge", 69.99, 59.99, [], ["Cardboard", "Wood Tokens", "Plastic Miniatures"], [], 4.5, "lbs", 11.8, 11.8, 4.0),
            ("Family Trivia Night", "1000+ questions, 2-8 players, ages 10+", "FunHouse", 29.99, 24.99, [], ["Cardboard", "Plastic"], [], 2.0, "lbs", 10.5, 10.5, 2.7),
            ("Puzzle World 1000pc", "Premium quality 1000-piece landscape puzzle", "PuzzleCo", 19.99, 16.99, [], ["Recycled Cardboard"], [], 1.5, "lbs", 10.0, 8.0, 2.0),
        ],
        "Building Sets": [
            ("Technic Supercar 3500pc", "Detailed 1:8 scale supercar with working gears", "BrickWorld", 449.99, None, ["Red/Black"], ["ABS Plastic"], [], 7.0, "lbs", 22.8, 14.9, 5.9),
            ("Architecture Skyline NYC", "Iconic NYC skyline model, 598 pieces", "BrickWorld", 59.99, 49.99, [], ["ABS Plastic"], [], 1.0, "lbs", 10.3, 7.5, 2.6),
            ("Space Station 864pc", "Modular space station with astronaut minifigures", "BrickWorld", 79.99, 69.99, [], ["ABS Plastic"], [], 2.5, "lbs", 15.0, 10.2, 3.5),
        ],
        "Kids Toys": [
            ("Remote Control Monster Truck", "4WD, waterproof, 2.4GHz, rechargeable battery", "ToyBlast", 49.99, 39.99, ["Red", "Blue", "Green"], ["ABS Plastic", "Rubber Tires"], [], 3.0, "lbs", 14.0, 10.0, 6.0),
            ("Dollhouse Dream Mansion", "3-story wooden dollhouse, 30 furniture pieces", "TinyWorld", 129.99, 109.99, ["Pink/White", "Natural Wood"], ["Sustainable Wood", "Non-Toxic Paint"], [], 18.0, "lbs", 24.0, 12.0, 28.0),
            ("STEM Robot Kit", "Programmable robot, 200+ configurations, ages 8+", "ToyBlast", 89.99, 79.99, ["Blue/White"], ["ABS Plastic", "Electronic Components"], [], 2.0, "lbs", 12.0, 8.0, 4.0),
            ("Plush Teddy Bear Giant 36\"", "Ultra-soft plush, hypoallergenic fill", "CuddlePals", 39.99, 34.99, ["Brown", "Cream", "Pink", "Gray"], ["Polyester Plush", "Hypoallergenic Fill"], [], 3.0, "lbs", 36.0, 18.0, 12.0),
        ],
    },
    "Health & Wellness": {
        "Supplements": [
            ("Daily Multivitamin Complex", "22 essential vitamins and minerals, 90 tablets", "VitaCore", 29.99, 24.99, [], ["Vitamins A-K", "Minerals", "Antioxidants"], ["60ct", "90ct", "180ct"], 0.3, "lbs", 2.0, 2.0, 4.0),
            ("Omega-3 Fish Oil 1000mg", "Triple-strength EPA/DHA, no fishy aftertaste", "VitaCore", 24.99, 19.99, [], ["EPA", "DHA", "Vitamin E"], ["60ct", "120ct"], 0.35, "lbs", 2.5, 2.5, 4.5),
            ("Protein Powder Whey Isolate", "25g protein per scoop, zero sugar, grass-fed", "FuelFit", 49.99, 39.99, [], ["Whey Protein Isolate"], ["2lb", "5lb"], 2.0, "lbs", 6.0, 6.0, 10.0),
            ("Probiotic 50 Billion CFU", "15 clinically studied strains, delayed-release", "VitaCore", 34.99, 29.99, [], ["Lactobacillus", "Bifidobacterium", "Prebiotic Fiber"], ["30ct", "60ct"], 0.2, "lbs", 2.0, 2.0, 3.5),
        ],
        "Wellness Devices": [
            ("Smart Scale Body Comp", "17 body metrics, Wi-Fi sync, family mode", "HealthTech", 69.99, 59.99, ["White", "Black"], ["Tempered Glass", "ITO Coating"], [], 3.5, "lbs", 12.0, 12.0, 1.0),
            ("Massage Gun Pro", "30 speed levels, 6 heads, 6-hour battery", "RecoverPro", 149.99, 129.99, ["Matte Black", "Silver", "Blue"], ["ABS Plastic", "Aluminum Motor Housing"], [], 2.5, "lbs", 9.5, 3.0, 3.0),
            ("Air Purifier HEPA H13", "True HEPA, covers 1100sqft, whisper-quiet", "PureAir", 199.99, 169.99, ["White", "Gray"], ["ABS Plastic", "H13 HEPA Filter"], [], 12.0, "lbs", 9.0, 9.0, 20.0),
            ("Essential Oil Diffuser", "500ml, 7 LED colors, timer, auto-shutoff", "ZenAroma", 29.99, 24.99, ["Wood Grain", "White", "Dark Wood"], ["BPA-Free Plastic", "Wood Veneer"], [], 1.0, "lbs", 6.5, 6.5, 6.0),
        ],
    },
    "Pet Supplies": {
        "Dog": [
            ("Premium Dry Dog Food 30lb", "Grain-free, real chicken, all life stages", "PawsNourish", 59.99, 49.99, [], ["Real Chicken", "Sweet Potato", "Peas"], ["5lb", "15lb", "30lb"], 30.0, "lbs", 22.0, 14.0, 6.0),
            ("Orthopedic Dog Bed Large", "Memory foam, waterproof liner, washable cover", "PetComfort", 79.99, 64.99, ["Gray", "Brown", "Navy"], ["Memory Foam", "Oxford Fabric", "Waterproof Liner"], ["M (30\")", "L (36\")", "XL (42\")"], 8.0, "lbs", 36.0, 28.0, 8.0),
            ("Retractable Dog Leash 26ft", "One-button lock, ergonomic grip, reflective tape", "PawWalk", 24.99, 19.99, ["Black", "Blue", "Red", "Pink"], ["Nylon Tape", "ABS Plastic Handle"], [], 0.8, "lbs", 6.0, 4.0, 2.5),
            ("GPS Dog Collar Tracker", "Real-time GPS, activity monitor, geofence alerts", "PetTech", 149.99, 129.99, ["Black", "Blue", "Orange"], ["Silicone", "Polycarbonate", "Stainless Steel"], ["S", "M", "L"], 0.3, "lbs", 2.8, 1.2, 0.8),
        ],
        "Cat": [
            ("Cat Tree Tower 62\"", "Multi-level with sisal posts, hammock, condo", "PetComfort", 89.99, 74.99, ["Gray", "Beige", "Brown"], ["Plush Fabric", "Sisal Rope", "Particle Board"], [], 35.0, "lbs", 24.0, 20.0, 62.0),
            ("Automatic Cat Feeder", "Wi-Fi enabled, 6L capacity, portion control", "PetTech", 69.99, 59.99, ["White", "Black"], ["BPA-Free Plastic", "Stainless Steel Bowl"], [], 3.5, "lbs", 8.0, 8.0, 14.0),
            ("Interactive Laser Toy", "Random patterns, adjustable speed, auto timer", "PetTech", 29.99, 24.99, ["White/Blue"], ["ABS Plastic"], [], 0.5, "lbs", 4.0, 4.0, 5.0),
        ],
    },
}

FIRST_NAMES = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda", "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Christopher", "Karen", "Daniel", "Lisa", "Matthew", "Nancy", "Anthony", "Betty", "Mark", "Sandra", "Steven", "Margaret", "Paul", "Ashley", "Andrew", "Dorothy", "Joshua", "Kimberly", "Kenneth", "Emily", "Kevin", "Donna", "Brian", "Michelle", "George", "Carol", "Timothy", "Amanda", "Ronald", "Melissa", "Jason", "Deborah"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts"]
STREETS = ["Main St", "Oak Ave", "Maple Dr", "Cedar Ln", "Pine St", "Elm St", "Washington Blvd", "Park Ave", "Lake Dr", "River Rd", "Sunset Blvd", "Highland Ave", "Broadway", "Market St", "College Ave", "Spring St", "Forest Dr", "Valley Rd", "Mountain View Ct", "Harbor Blvd"]
CITIES_STATES = [("New York", "NY", "10001"), ("Los Angeles", "CA", "90001"), ("Chicago", "IL", "60601"), ("Houston", "TX", "77001"), ("Phoenix", "AZ", "85001"), ("Philadelphia", "PA", "19101"), ("San Antonio", "TX", "78201"), ("San Diego", "CA", "92101"), ("Dallas", "TX", "75201"), ("San Jose", "CA", "95101"), ("Austin", "TX", "73301"), ("Jacksonville", "FL", "32099"), ("Fort Worth", "TX", "76101"), ("Columbus", "OH", "43085"), ("Charlotte", "NC", "28201"), ("Indianapolis", "IN", "46201"), ("San Francisco", "CA", "94101"), ("Seattle", "WA", "98101"), ("Denver", "CO", "80201"), ("Nashville", "TN", "37201"), ("Portland", "OR", "97201"), ("Miami", "FL", "33101"), ("Atlanta", "GA", "30301"), ("Boston", "MA", "02101"), ("Raleigh", "NC", "27601")]
CARRIERS = ["FedEx", "UPS", "USPS", "DHL", "OnTrac"]
CARRIER_URLS = {"FedEx": "https://www.fedex.com/fedextrack/?trknbr=", "UPS": "https://www.ups.com/track?tracknum=", "USPS": "https://tools.usps.com/go/TrackConfirmAction?tLabels=", "DHL": "https://www.dhl.com/us-en/home/tracking.html?tracking-id=", "OnTrac": "https://www.ontrac.com/tracking/?number="}
PROMO_CODES = [None, None, None, None, None, "SAVE10", "WELCOME15", "FLASH20", "VIP25", "SUMMER10"]
SHIPPING_METHODS = ["standard", "express", "overnight", "economy"]
PAYMENT_METHODS = [("credit_card", "Visa", "4"), ("credit_card", "Mastercard", "5"), ("credit_card", "Amex", "3"), ("debit_card", "Visa Debit", "4"), ("paypal", "PayPal", None), ("apple_pay", "Apple Pay", None)]
ORDER_STATUSES = ["pending", "confirmed", "processing", "shipped", "out_for_delivery", "delivered", "cancelled", "returned"]
RETURN_REASONS = ["Item not as described", "Wrong size", "Defective product", "Changed my mind", "Better price found", "Arrived too late", "Wrong item received", "Damaged during shipping"]
SHIPPING_LOCATIONS = ["Local sorting facility", "Regional distribution center", "In transit - Memphis, TN", "In transit - Louisville, KY", "In transit - Indianapolis, IN", "Out for delivery", "Delivered to front door", "Customs processing", "Departed origin facility", "Arrived at destination city"]


def _gen_products() -> list[Product]:
    products: list[Product] = []
    pid = 1

    for category, subcats in CATEGORIES.items():
        for subcat, items in subcats.items():
            for item_data in items:
                name, desc, brand, price = item_data[0], item_data[1], item_data[2], item_data[3]
                sale = item_data[4] if isinstance(item_data[4], float) else None
                colors, materials, sizes = item_data[5] if len(item_data) > 5 else [], item_data[6] if len(item_data) > 6 else [], item_data[7] if len(item_data) > 7 else []
                weight = item_data[8] if len(item_data) > 8 else None
                w_unit = item_data[9] if len(item_data) > 9 else "lbs"
                length = item_data[10] if len(item_data) > 10 else None
                width = item_data[11] if len(item_data) > 11 else None
                height = item_data[12] if len(item_data) > 12 else None

                sku = f"SKU-{category[:3].upper()}-{subcat[:3].upper()}-{pid:04d}"
                product_id = f"PROD-{pid:04d}"

                products.append(Product(
                    product_id=product_id,
                    name=name,
                    description=desc,
                    category=category,
                    subcategory=subcat,
                    brand=brand,
                    price=price,
                    sale_price=sale,
                    sku=sku,
                    weight=weight,
                    weight_unit=w_unit,
                    length=length,
                    width=width,
                    height=height,
                    dimension_unit="in",
                    colors=colors or [],
                    materials=materials or [],
                    sizes=sizes or [],
                    stock_quantity=random.randint(0, 500),
                    is_active=True,
                    rating=round(random.uniform(3.5, 5.0), 1),
                    review_count=random.randint(5, 2500),
                    ships_from=random.choice(["US East Warehouse", "US West Warehouse", "US Central Warehouse"]),
                    shipping_weight=weight,
                    is_free_shipping=price >= 50.0,
                    estimated_ship_days=random.choice([1, 2, 3, 5]),
                    tags=[category.lower(), subcat.lower(), brand.lower()],
                    image_url=f"https://cdn.example.com/products/{product_id.lower()}.jpg",
                ))
                pid += 1

    # Pad to 250 with variants
    existing_count = len(products)
    variant_templates = list(products)
    while len(products) < 250:
        base = random.choice(variant_templates)
        pid += 1
        variant_suffix = random.choice(["Pro", "Lite", "Plus", "Max", "SE", "V2", "Elite", "Sport", "Mini", "XL"])
        price_mult = random.uniform(0.7, 1.5)
        new_price = round(base.price * price_mult, 2)

        products.append(Product(
            product_id=f"PROD-{pid:04d}",
            name=f"{base.name} {variant_suffix}",
            description=f"{variant_suffix} edition of {base.name}. {base.description}",
            category=base.category,
            subcategory=base.subcategory,
            brand=base.brand,
            price=new_price,
            sale_price=round(new_price * 0.85, 2) if random.random() > 0.6 else None,
            sku=f"SKU-{base.category[:3].upper()}-{base.subcategory[:3].upper()}-{pid:04d}",
            weight=base.weight,
            weight_unit=base.weight_unit,
            length=base.length,
            width=base.width,
            height=base.height,
            dimension_unit="in",
            colors=base.colors,
            materials=base.materials,
            sizes=base.sizes,
            stock_quantity=random.randint(0, 300),
            is_active=True,
            rating=round(random.uniform(3.5, 5.0), 1),
            review_count=random.randint(5, 1500),
            ships_from=random.choice(["US East Warehouse", "US West Warehouse", "US Central Warehouse"]),
            shipping_weight=base.shipping_weight,
            is_free_shipping=new_price >= 50.0,
            estimated_ship_days=random.choice([1, 2, 3, 5]),
            tags=base.tags,
            image_url=f"https://cdn.example.com/products/prod-{pid:04d}.jpg",
        ))

    logger.info("Generated {} products", len(products))
    return products


def _gen_customers() -> list[Customer]:
    customers: list[Customer] = []
    for i in range(1, 51):
        fn = FIRST_NAMES[i - 1]
        ln = LAST_NAMES[i - 1]
        city, state, zip_code = random.choice(CITIES_STATES)
        tier = random.choices(["bronze", "silver", "gold", "platinum"], weights=[40, 30, 20, 10])[0]

        customers.append(Customer(
            customer_id=f"CUST-{i:04d}",
            first_name=fn,
            last_name=ln,
            email=f"{fn.lower()}.{ln.lower()}@email.com",
            phone=f"+1-{random.randint(200,999)}-{random.randint(100,999)}-{random.randint(1000,9999)}",
            address_line1=f"{random.randint(100,9999)} {random.choice(STREETS)}",
            city=city,
            state=state,
            zip_code=zip_code,
            country="US",
            membership_tier=tier,
            loyalty_points=random.randint(0, 15000),
            total_spent=0.0,
            order_count=0,
        ))
    logger.info("Generated {} customers", len(customers))
    return customers


def _gen_orders(customers: list[Customer], products: list[Product]) -> tuple[list[Order], list[OrderItem], list[Shipping], list[Payment], list[Return]]:
    now = datetime.now(timezone.utc)
    orders: list[Order] = []
    order_items: list[OrderItem] = []
    shipments: list[Shipping] = []
    payments: list[Payment] = []
    returns: list[Return] = []

    for i in range(1, 201):
        cust = random.choice(customers)
        order_id = f"ORD-{10000 + i}"
        created_days_ago = random.randint(0, 90)
        created_at = now - timedelta(days=created_days_ago, hours=random.randint(0, 23))

        # Pick status based on age
        if created_days_ago < 1:
            status = random.choice(["pending", "confirmed"])
        elif created_days_ago < 3:
            status = random.choice(["confirmed", "processing", "shipped"])
        elif created_days_ago < 7:
            status = random.choice(["processing", "shipped", "out_for_delivery", "delivered"])
        elif created_days_ago < 14:
            status = random.choice(["shipped", "delivered", "delivered", "delivered"])
        else:
            status = random.choices(["delivered", "delivered", "delivered", "cancelled", "returned"], weights=[60, 10, 10, 10, 10])[0]

        # Items (1-4 per order)
        num_items = random.choices([1, 2, 3, 4], weights=[50, 30, 15, 5])[0]
        chosen_products = random.sample(products, min(num_items, len(products)))
        subtotal = 0.0
        for prod in chosen_products:
            qty = random.choices([1, 2, 3], weights=[70, 25, 5])[0]
            effective_price = prod.sale_price or prod.price
            item_total = round(effective_price * qty, 2)
            subtotal += item_total

            order_items.append(OrderItem(
                order_id=order_id,
                product_id=prod.product_id,
                product_name=prod.name,
                quantity=qty,
                unit_price=effective_price,
                total_price=item_total,
                selected_color=random.choice(prod.colors) if prod.colors else None,
                selected_size=random.choice(prod.sizes) if prod.sizes else None,
                selected_material=random.choice(prod.materials) if prod.materials else None,
            ))

        promo = random.choice(PROMO_CODES)
        discount_pct = 0
        if promo:
            discount_pct = int("".join(c for c in promo if c.isdigit())) / 100
        discount = round(subtotal * discount_pct, 2)
        tax = round((subtotal - discount) * 0.08, 2)
        ship_method = random.choice(SHIPPING_METHODS)
        ship_cost = {"standard": 5.99, "express": 14.99, "overnight": 24.99, "economy": 0.0}[ship_method]
        if subtotal >= 50:
            ship_cost = 0.0
        total = round(subtotal - discount + tax + ship_cost, 2)

        city, state, zip_code = random.choice(CITIES_STATES)
        ship_addr = {"name": f"{cust.first_name} {cust.last_name}", "line1": cust.address_line1, "city": city, "state": state, "zip": zip_code, "country": "US"}

        orders.append(Order(
            order_id=order_id,
            customer_id=cust.customer_id,
            status=status,
            subtotal=subtotal,
            discount_amount=discount,
            tax_amount=tax,
            shipping_cost=ship_cost,
            total_amount=total,
            shipping_address=ship_addr,
            billing_address=ship_addr,
            promo_code=promo,
            created_at=created_at,
            updated_at=created_at + timedelta(hours=random.randint(1, 48)),
        ))

        cust.order_count += 1
        cust.total_spent += total

        # Shipping record
        carrier = random.choice(CARRIERS)
        tracking = hashlib.md5(f"{order_id}-{carrier}".encode()).hexdigest()[:16].upper()
        tracking_url = f"{CARRIER_URLS[carrier]}{tracking}"

        ship_status = "pending"
        shipped_date = None
        est_delivery = None
        delivered_date = None
        current_loc = None
        status_history = []

        if status in ("shipped", "out_for_delivery", "delivered", "returned"):
            shipped_date = created_at + timedelta(days=random.randint(1, 3))
            est_delivery = shipped_date + timedelta(days=random.randint(2, 7))
            ship_status = "in_transit"
            status_history.append({"status": "label_created", "location": "Origin warehouse", "timestamp": str(created_at + timedelta(hours=6))})
            status_history.append({"status": "picked_up", "location": random.choice(SHIPPING_LOCATIONS[:3]), "timestamp": str(shipped_date)})

            if status in ("out_for_delivery",):
                ship_status = "out_for_delivery"
                current_loc = "Local delivery facility"
                status_history.append({"status": "out_for_delivery", "location": f"{city}, {state}", "timestamp": str(est_delivery - timedelta(hours=6))})

            if status in ("delivered", "returned"):
                ship_status = "delivered"
                delivered_date = est_delivery - timedelta(days=random.randint(0, 2))
                current_loc = "Delivered"
                status_history.append({"status": "delivered", "location": f"{city}, {state}", "timestamp": str(delivered_date)})
        elif status == "processing":
            ship_status = "label_created"
            status_history.append({"status": "label_created", "location": "Origin warehouse", "timestamp": str(created_at + timedelta(hours=12))})
        elif status == "cancelled":
            ship_status = "cancelled"

        shipments.append(Shipping(
            order_id=order_id,
            carrier=carrier,
            tracking_number=tracking,
            tracking_url=tracking_url,
            method=ship_method,
            status=ship_status,
            shipped_date=shipped_date,
            estimated_delivery=est_delivery,
            delivered_date=delivered_date,
            current_location=current_loc,
            weight=round(sum(p.weight or 1.0 for p in chosen_products), 1),
            dimensions=f"{random.randint(6,24)}x{random.randint(6,18)}x{random.randint(4,12)} in",
            status_history=status_history,
        ))

        # Payment
        pay_method, card_brand, prefix = random.choice(PAYMENT_METHODS)
        txn_id = f"TXN-{uuid.uuid4().hex[:12].upper()}"
        last4 = f"{prefix}{random.randint(100,999)}" if prefix else None
        pay_status = "completed"
        if status == "cancelled":
            pay_status = random.choice(["refunded", "completed"])
        elif status == "pending":
            pay_status = random.choice(["pending", "completed"])

        payments.append(Payment(
            order_id=order_id,
            method=pay_method,
            transaction_id=txn_id,
            status=pay_status,
            amount=total,
            currency="USD",
            last_four=last4,
            card_brand=card_brand,
            billing_name=f"{cust.first_name} {cust.last_name}",
            created_at=created_at,
        ))

        # Returns (for returned/cancelled after delivery)
        if status == "returned":
            reason = random.choice(RETURN_REASONS)
            ret_status = random.choice(["requested", "approved", "completed"])
            refund_amt = total if ret_status == "completed" else round(total * 0.9, 2)
            returns.append(Return(
                order_id=order_id,
                reason=reason,
                status=ret_status,
                refund_amount=refund_amt,
                refund_method=pay_method,
                return_tracking=hashlib.md5(f"RET-{order_id}".encode()).hexdigest()[:12].upper(),
                created_at=created_at + timedelta(days=random.randint(7, 20)),
                resolved_at=(created_at + timedelta(days=random.randint(20, 30))) if ret_status == "completed" else None,
            ))

    # Update customer totals
    for cust in customers:
        cust.total_spent = round(cust.total_spent, 2)
        cust.membership_tier = (
            "platinum" if cust.total_spent > 5000 else
            "gold" if cust.total_spent > 2000 else
            "silver" if cust.total_spent > 500 else "bronze"
        )
        cust.loyalty_points = int(cust.total_spent * 10)

    logger.info("Generated {} orders, {} items, {} shipments, {} payments, {} returns",
                len(orders), len(order_items), len(shipments), len(payments), len(returns))
    return orders, order_items, shipments, payments, returns


async def seed_all() -> None:
    engine = create_async_engine(settings.database_url, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Drop and recreate all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created")

    products = _gen_products()
    customers = _gen_customers()
    orders, order_items, shipments, payment_records, return_records = _gen_orders(customers, products)

    async with session_factory() as session:
        session.add_all(products)
        await session.flush()
        logger.info("Products inserted")

        session.add_all(customers)
        await session.flush()
        logger.info("Customers inserted")

        session.add_all(orders)
        await session.flush()
        logger.info("Orders inserted")

        session.add_all(order_items)
        await session.flush()
        logger.info("Order items inserted")

        session.add_all(shipments)
        await session.flush()
        logger.info("Shipping records inserted")

        session.add_all(payment_records)
        await session.flush()
        logger.info("Payment records inserted")

        session.add_all(return_records)
        await session.flush()
        logger.info("Return records inserted")

        await session.commit()

    await engine.dispose()
    logger.info("=== ALL DATA SEEDED SUCCESSFULLY ===")


async def main() -> None:
    # Seed DB
    await seed_all()

    # Seed ChromaDB policies
    from src.repository.chroma_adapter import ChromaAdapter
    from data.seed_policies import POLICIES
    logger.info("Seeding {} policy documents into ChromaDB", len(POLICIES))
    chroma = ChromaAdapter()
    await chroma.add_documents(POLICIES)
    logger.info("All seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())
