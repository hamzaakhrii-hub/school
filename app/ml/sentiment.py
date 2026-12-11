"""Review sentiment analysis.

A TF-IDF (word 1-2 grams + character 3-5 grams) + Logistic Regression classifier is
trained at start-up on a labelled corpus of 200 of restaurant reviews (English with some
Roman Urdu). Character n-grams make it robust to spelling variants common in
Pakistani reviews ("bohat", "bahut", "boht"). Aspect detection uses a keyword
lexicon, and each aspect is scored with the same model on the clause that mentions it.
"""
import re
import threading

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

POSITIVE = """
The food was absolutely delicious and the service was quick
Best biryani I have had in Lahore, will definitely come back
Amazing taste and very friendly staff
Karahi was perfectly cooked and full of flavour
Loved the ambience, great place for a family dinner
Fresh naan and tasty kebabs, highly recommended
Great value for money, portions were generous
Waiter was very polite and helpful
Excellent experience from start to finish
Delivery arrived hot and on time
The desserts were heavenly, gulab jamun was soft and warm
Clean place, quick service and lovely food
Superb flavours, everything was fresh
Really enjoyed the mint margarita, so refreshing
Staff made our anniversary special, thank you
Food quality is consistently good every time
Fantastic chapli kebab, crispy and juicy
Very hygienic kitchen and courteous staff
Prices are reasonable for the quality you get
Wonderful dinner, the seekh kebabs melted in the mouth
bohat maza aya khana bohat zabardast tha
khana bohat lazeez tha aur service bhi achi thi
boht acha experience tha zaroor dobara aayenge
staff bohat achay hain aur khana fresh tha
The packaging was neat and the food was still hot
Quick to serve even on a busy weekend
Perfect spice level, exactly how I like it
I am impressed with the taste and presentation
A gem of a restaurant, five stars
The manager personally checked on us, great hospitality
Tasty food, cozy seating and soft music
Every dish was cooked to perfection
Lovely flavours and generous portions for the price
Highly satisfied, recommended to my friends
Kheer was creamy and just the right sweetness
The burger was juicy and the fries were crispy
Comfortable atmosphere and attentive waiters
Ordered online and it was smooth and fast
Good food good people good vibes
Outstanding mutton karahi, tender meat
Fresh salad and well seasoned grilled chicken
The daal makhni was rich and creamy, loved it
Excellent customer service, they fixed our order instantly
Beautiful interior and very calm environment
The lassi was thick and authentic
Will order again, the family loved it
Quick delivery and friendly rider
Very tasty and affordable
Great taste great service
The best dining experience this year
""".strip().splitlines()

NEGATIVE = """
The food was cold and tasteless
Service was extremely slow, we waited over an hour
Very rude waiter, will not come back
Biryani was too oily and the rice was overcooked
Overpriced for such small portions
The table was dirty and nobody cleaned it
Delivery was late and the food arrived cold
Found a hair in my curry, disgusting
Karahi was too salty and the meat was hard
Terrible experience, total waste of money
They forgot half of my order
The naan was stale and chewy
Bad hygiene, washrooms were filthy
Manager did not listen to our complaint
Very noisy and crowded, could not enjoy the meal
The chicken was undercooked, felt sick later
Waited 40 minutes just for drinks
Not worth the price at all
Disappointed with the quality this time
Staff ignored us for a long time
khana bilkul thanda tha aur bekar tha
service bohat slow thi aur waiter badtameez tha
paisay zaya ho gaye khana acha nahi tha
order late aaya aur khana kharab tha
The fries were soggy and the burger was burnt
Air conditioning was not working, very hot inside
Wrong order delivered and no apology
The dessert tasted old and stale
Too spicy, could not eat it
Booking was confirmed but they gave our table away
Rider was rude and asked for extra money
Portion size has reduced a lot, not happy
Bill had extra charges we did not order
Worst kebabs I have ever had
Unprofessional staff and poor management
The meat smelled bad
Long queue and no one to guide us
The drink was watery and flavourless
I will never order from here again
Poor packaging, the gravy leaked everywhere
""".strip().splitlines()

NEUTRAL = """
The food was okay, nothing special
Average experience overall
Service was fine but the food could be better
It was decent for a quick lunch
Prices are normal for this area
The place was a bit crowded but manageable
Food was good but service was slow
Nice ambience but the food was average
Ordered biryani and karahi for dinner
We visited on Sunday evening with family
Taste was alright, portion was fine
Not bad, not great either
Delivery took the usual time
The menu has a lot of options
Parking was available outside
Came for a business lunch today
theek tha bas normal sa khana tha
khana theek tha lekin service slow thi
It is an ordinary restaurant
Some dishes were good while others were bland
Reasonable place, might visit again sometime
They accept card payments
The restaurant is located near the main road
The kebabs were fine but the naan was cold
Mixed feelings about the visit
Food was acceptable for the price
We had to wait a bit but it was okay
Standard taste like other restaurants
The music was loud but the food was decent
Fair experience overall
""".strip().splitlines()

ASPECTS = {
    "food": ["food", "taste", "tasty", "biryani", "karahi", "kebab", "naan", "flavour", "flavor", "dish",
             "meat", "chicken", "rice", "dessert", "burger", "fries", "curry", "spice", "spicy", "salty",
             "khana", "lazeez", "fresh", "stale", "cooked", "daal", "kheer", "lassi", "drink"],
    "service": ["service", "waiter", "staff", "manager", "rude", "polite", "friendly", "slow", "quick",
                "waited", "wait", "hospitality", "attentive", "ignored", "badtameez"],
    "price": ["price", "priced", "overpriced", "value", "money", "expensive", "cheap", "affordable",
              "bill", "charges", "paisay", "worth"],
    "ambience": ["ambience", "atmosphere", "interior", "music", "noisy", "crowded", "seating", "clean",
                 "dirty", "hygiene", "hygienic", "washroom", "washrooms", "air conditioning", "environment"],
    "delivery": ["delivery", "rider", "packaging", "delivered", "arrived", "online", "late"],
}

POSITIVE += ['Absolutely loved everything we ordered', 'The chef did a brilliant job with the karahi', 'Service was prompt and the waiters were smiling', 'The tikka was smoky and juicy, just perfect', 'Such a pleasant evening, thank you team', 'Everything was hot, fresh and tasty', 'The naan was soft and fluffy', 'Super quick delivery and the food was still warm', 'Our waiter recommended great dishes', 'The pulao was fragrant and well cooked', 'Really happy with the food and the service', 'Nice and clean place with polite staff', 'Delicious food at a fair price', 'Kids loved the fries and the burger', 'The malai boti was so tender and creamy', 'Very good taste, worth every rupee', 'We had a great time, food was excellent', 'Top quality meat and perfect seasoning', 'Friendly staff made us feel at home', 'Food was great and arrived quickly', 'I enjoyed the meal a lot', 'Very satisfying dinner, everyone was happy', 'Wonderful taste and quick service', 'Great place, great food, great staff', 'The chai was perfect after dinner', 'Mouth watering biryani with lovely aroma', 'Lovely food and fast service', 'Amazing value deals and tasty food', 'khana zabardast tha staff bhi bohat acha', 'bohat tasty biryani thi maza aa gaya']
NEGATIVE += ['Food was bland and had no taste', 'The waiter was careless and rude to us', 'Our food took ages to arrive', 'Way too expensive and portions were tiny', 'The kebabs were burnt and dry', 'Cold food and slow service, very disappointed', 'The place was dirty and smelled bad', 'They charged us for items we never ordered', 'The rice was hard and undercooked', 'Horrible service, nobody cared about us', 'The delivery rider was very late', 'Food was stale and tasted old', 'Extremely disappointing meal', 'The gravy was too oily and salty', 'Not happy at all with this place', 'The staff argued with us about the bill', 'Awful taste, I could not finish it', 'Very poor quality food', 'Never coming back here again', 'The order was wrong and cold', 'khana bekar tha bilkul maza nahi aya', 'service bohat buri thi aur khana late aaya', 'The burger was soggy and cold', 'Rude manager and slow kitchen', 'Bad experience from start to end', 'The naan was burnt and hard', 'Waiting time was too long', 'Overpriced and tasteless', 'Unhygienic kitchen and dirty plates', 'Food made me sick']
NEUTRAL += ['We ordered karahi, naan and drinks', 'It was an okay meal', 'Food was average and service was average', 'Nothing to complain about but nothing amazing', 'The restaurant was moderately busy', 'Decent food, normal prices', 'We came here for lunch on Friday', 'The taste was neither good nor bad', 'Service was okay, food was okay', 'Usual experience like any other place', 'Food was fine but a bit slow', 'It was alright for a quick bite', 'The place is okay for families', 'Some items were good, some were average', 'Average taste for the price', 'theek thak tha khana', 'normal experience tha', 'The portion was standard', 'Medium spicy, as expected', 'We may try other dishes next time']

NEGATIONS = r"\b(not|no|never|nahi|nahin|didn't|didnt|wasn't|wasnt|isn't|isnt|don't|dont|bilkul nahi)\s+(\w+)"


def _normalise(text):
    """Join negations with the next word so 'not good' differs from 'good'."""
    return re.sub(NEGATIONS, lambda m: f"{m.group(1)}_{m.group(2)}", text.lower())


_lock = threading.Lock()
_model = None
_metrics = None


def _build():
    texts = POSITIVE + NEGATIVE + NEUTRAL
    labels = ["positive"] * len(POSITIVE) + ["negative"] * len(NEGATIVE) + ["neutral"] * len(NEUTRAL)
    pipe = Pipeline([
        ("features", FeatureUnion([
            ("words", TfidfVectorizer(ngram_range=(1, 2), preprocessor=_normalise, sublinear_tf=True)),
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, sublinear_tf=True,
                                      min_df=2)),
        ])),
        ("clf", LogisticRegression(C=8.0, max_iter=2000, class_weight="balanced")),
    ])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scores = cross_val_score(pipe, texts, labels, cv=cv, scoring="accuracy")
    pipe.fit(texts, labels)
    metrics = {"model": "TF-IDF (word 1-2 + char 2-5 grams, negation-aware) + Logistic Regression",
               "training_examples": len(texts),
               "classes": {"positive": len(POSITIVE), "negative": len(NEGATIVE), "neutral": len(NEUTRAL)},
               "cv_accuracy": round(float(np.mean(scores)), 3),
               "cv_accuracy_std": round(float(np.std(scores)), 3)}
    return pipe, metrics


def get_model():
    global _model, _metrics
    if _model is None:
        with _lock:
            if _model is None:
                _model, _metrics = _build()
    return _model


def model_info():
    get_model()
    return _metrics


def _classify(text):
    model = get_model()
    probs = model.predict_proba([text])[0]
    classes = list(model.classes_)
    p = dict(zip(classes, probs))
    label = str(classes[int(np.argmax(probs))])
    return label, {str(k): float(v) for k, v in p.items()}


def analyze(text):
    text = (text or "").strip()
    if not text:
        return {"label": "neutral", "score": 0.0, "confidence": 0.0, "aspects": []}
    label, p = _classify(text)
    polarity = round(float(p.get("positive", 0) - p.get("negative", 0)), 3)
    clauses = [c.strip() for c in re.split(r"[.!?;]|\bbut\b|\blekin\b|\bhowever\b", text, flags=re.I) if c.strip()]
    aspects = []
    for aspect, words in ASPECTS.items():
        hits = [c for c in clauses if any(re.search(rf"\b{re.escape(w)}\b", c, re.I) for w in words)]
        if hits:
            a_label, _ = _classify(" ".join(hits))
            aspects.append({"aspect": aspect, "sentiment": a_label})
    return {"label": label, "score": polarity, "confidence": round(float(max(p.values())), 3),
            "probabilities": {k: round(float(v), 3) for k, v in p.items()}, "aspects": aspects}
