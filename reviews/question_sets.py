# reviews/question_sets.py
QUESTION_SETS = {
    "hotels": [
        {"id":"cleanliness","label":"Room cleanliness","type":"rating","min":1,"max":5,"required":True},
        {"id":"service","label":"Staff & service","type":"rating","min":1,"max":5,"required":True},
        {"id":"location","label":"Location convenience","type":"rating","min":1,"max":5,"required":False},
        {"id":"noise","label":"Noise level at night","type":"select_one","choices":["Quiet","Moderate","Loud"]},
        {"id":"open","label":"Anything a traveler should know?","type":"text","max_length":400}
    ],
    "restaurants": [
        {"id":"food_quality","label":"Food quality","type":"rating","min":1,"max":5,"required":True},
        {"id":"value","label":"Value for money","type":"rating","min":1,"max":5,"required":True},
        {"id":"wait","label":"Wait time","type":"select_one","choices":["<15 min","15–30 min","30–60 min",">60 min"]},
        {"id":"diet","label":"Dietary options","type":"select_many","choices":["Vegetarian","Vegan","Gluten-free","Halal","Kosher"]},
        {"id":"open","label":"Must-try dish or tip","type":"text","max_length":200}
    ],
    "tours": [
        {"id":"guide_quality","label":"Guide’s knowledge & engagement","type":"rating","min":1,"max":5,"required":True},
        {"id":"value_time","label":"Worth the time & price","type":"rating","min":1,"max":5,"required":True},
        {"id":"group_size","label":"Group size vs. expectation","type":"select_one","choices":["Smaller","As expected","Larger"]},
        {"id":"intensity","label":"Physical intensity","type":"scale","min":1,"max":5,"labels":{"1":"Relaxed","5":"Strenuous"}},
        {"id":"open","label":"Pro tip / watch-outs","type":"text","max_length":300}
    ],
    "cruises": [
        {"id":"cabin","label":"Cabin comfort & cleanliness","type":"rating","min":1,"max":5,"required":True},
        {"id":"dining","label":"Dining quality","type":"rating","min":1,"max":5,"required":True},
        {"id":"excursions","label":"Shore excursions","type":"rating","min":1,"max":5},
        {"id":"crowds","label":"Crowd & queue management","type":"select_one","choices":["Poor","Okay","Good","Excellent"]},
        {"id":"open","label":"Would you sail this line again? Why/why not?","type":"text","max_length":300}
    ],
}