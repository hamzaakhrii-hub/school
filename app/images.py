"""Real dish photographs from Wikimedia Commons (free licences: CC BY / CC BY-SA / public domain).

The server downloads each photo from Wikimedia once, stores it on the data volume and
serves it from its own address (/photos/<width>/<file>), so phones never depend on
Wikimedia hot-linking. Each photo's author and licence are on its Commons file page (see `credits()`),
and the public website links to them in its "Photo credits" section.
"""
from urllib.parse import quote

COMMONS = "https://commons.wikimedia.org/wiki/"

DISH_PHOTOS = {
    "Chicken Corn Soup": "An aesthetic Chicken Sweetcorn soup.jpg",
    "Chapli Kebab": "Peshawari Chapli Kabab by Chef Nina.jpg",
    "Seekh Kebab": "Mutton Seekh Kabab.JPG",
    "Chicken Karahi": "Chicken Karahi in Pakistan.jpg",
    "Mutton Karahi": "Mutton Karahi.JPG",
    "Chicken Tikka": "Chickentikka2.jpg",
    "Malai Boti": "Chicken Malai Boti.JPG",
    "Chicken Biryani": "The art of \"BIRYANI\".jpg",
    "Beef Pulao": "Punjabi pullao.JPG",
    "Zinger Burger": "Fried chicken Burger in Milan, Italy.jpg",
    "Club Sandwich": "Club Sandwich With Fries.jpg",
    "French Fries": "Truffle Fries (Unsplash).jpg",
    "Daal Makhni": "Dal Makhani 01.jpg",
    "Mix Vegetable": "Tawa sabji.jpg",
    "Roti": "Tandoori rotti.jpg",
    "Garlic Naan": "Butter Garlic Naan.jpg",
    "Butter Naan": "Butter Naan 2.jpg",
    "Raita": "Cucumber Mint Raita.jpg",
    "Fresh Salad": "Vegetable Salad (Unsplash).jpg",
    "Mint Margarita": "When life gives you lemon, make lemonade (Unsplash).jpg",
    "Sweet Lassi": "Lassi 4.jpg",
    "Soft Drink": "Glass cola.jpg",
    "Doodh Patti Chai": "Tea cup (Unsplash).jpg",
    "Gulab Jamun": "Gulab Jamun.jpg",
    "Kheer": "Kheer Rice Pudding Indian Sweet Buffalo New York.jpg",
}

SITE_PHOTOS = {
    "hero": "Restaurant at dusk (Unsplash).jpg",
    "story": "Fresh Ingredients (Unsplash).jpg",
    "chef": "Chefs at Work (Unsplash).jpg",
    "spices": "Fragrant Spices (Unsplash).jpg",
    "reserve": "Elegant dinner table (Unsplash).jpg",
}


def _key(filename):
    return quote(filename.replace(" ", "_"))


# Wikimedia only pre-renders these thumbnail widths; other sizes are throttled.
WIDTHS = (500, 960, 1280, 1920)


def photo_url(filename, width=1280):
    width = min(WIDTHS, key=lambda w: abs(w - width))
    return f"/photos/{width}/{_key(filename)}"


def all_photo_files():
    return set(DISH_PHOTOS.values()) | set(SITE_PHOTOS.values()) | {g[0] for g in GALLERY}


def dish_photo(name, width=1280):
    f = DISH_PHOTOS.get(name)
    return photo_url(f, width) if f else None


# Large showcase photos for the website's food gallery (none repeats a dish photo).
GALLERY = [
    ("Fast Food for Lunch (Unsplash).jpg", "Burgers & Fries", "Crispy, juicy and made to order"),
    ("Grill Out (Unsplash).jpg", "Charcoal Grill", "Straight off the coals"),
    ("Hyderabadi Chicken Biryani.jpg", "Dum Biryani", "Layered basmati, slow-cooked on dum"),
    ("Gourmet Chef (Unsplash).jpg", "Chef's Table", "Plated with care"),
    ("Burger, Fries, and Juice (Unsplash).jpg", "Meal Deals", "Burger, fries and a cold drink"),
    ("Dinner at a bistro (Unsplash).jpg", "Evenings at RestoLux", "Warm light, good company"),
]

MANAGED_PREFIX = "/photos/"
LEGACY_PREFIX = f"{COMMONS}Special:FilePath/"


def credits():
    files = sorted(all_photo_files())
    return [{"file": f, "source": f"{COMMONS}File:{_key(f)}"} for f in files]
