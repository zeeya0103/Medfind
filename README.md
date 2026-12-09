# MedFind — Smart Medicine Availability System

MedFind is a Flask + SQLite medicine-discovery demo that helps users find nearby pharmacy stock and make a practical decision using availability, freshness, distance and price.

## Added demo-ready features

1. **Medicine Guide** — uses, general usage guidance, side effects, safety notes and pharmacist/clinician-directed alternatives.
2. **Nearby Pharmacy Map** — Leaflet + OpenStreetMap map with stock colour coding: green/in stock, yellow/low, red/out.
3. **Emergency / 24×7 Finder** — open-now/24×7 pharmacy filtering and emergency-ready pharmacy display.
4. **Price Comparison** — pharmacy-level pack prices and lowest-price sorting.
5. **Home Delivery Request** — simulated delivery request flow stored in SQLite.
6. **About & Support** — mission, FAQ and support form demo.
7. **Health Tips** — storage, expiry, generic/brand and medicine-safety guidance.
8. **User Profile** — saved location, favourite pharmacies and recent searches.
9. **Notifications** — in-app stock/request notification center.
10. Existing **pharmacy partner dashboard** for inventory updates, plus the original availability ranking logic.

## Tech stack

- Python / Flask
- SQLite
- HTML, CSS, vanilla JavaScript
- Leaflet.js + OpenStreetMap tiles (no map API key)
- NumPy / scikit-learn / joblib for the optional ranking model

## Setup

```bash
pip install -r requirements.txt
python seed.py
python app.py
```

Open `http://127.0.0.1:5000`.

The app includes demo pharmacy credentials in the pharmacy dashboard. The Quick Demo button signs in as MedPlus Pharmacy.

## Important note

The medicine guide is educational demo content. It is not a prescribing or diagnosis system. Antibiotics, insulin, cardiovascular medicines and other prescription medicines should only be used or substituted according to a qualified clinician/pharmacist's advice.

## Data model

The seed script creates pharmacies, medicines, inventory, prices, a demo user, availability requests, delivery requests, favourites, search history and notifications.
