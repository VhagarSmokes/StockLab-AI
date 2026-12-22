import pandas as pd
import joblib
import re

from pathlib import Path

from sklearn.feature_extraction.text import (
    TfidfVectorizer
)

from sklearn.linear_model import LogisticRegression

from sklearn.pipeline import Pipeline

from sklearn.metrics import (
    classification_report,
    accuracy_score
)

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA = BASE_DIR / "data"
MODELS = BASE_DIR / "models"
REPORTS = BASE_DIR / "reports"

MODELS.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)

# Synthetic training reviews
reviews = {

    "Positive": [
        "Excellent product quality",
        "Very fresh milk",
        "Amazing customer service",
        "Fast delivery and great packaging",
        "Really happy with my purchase",
        "Wonderful shopping experience",
        "Highly recommended product",
        "Great value for money",
        "Perfect quality and taste",
        "Delivery was quick and efficient",
        "The product was delicious",
        "I love this product",
        "Very satisfied with the service",
        "Fresh and affordable milk",
        "Outstanding customer support",
        "Good quality product",
        "Best shopping experience",
        "Everything was excellent",
        "Very reliable delivery",
        "Packaging was perfect"
    ],

    "Negative": [
        "Terrible product quality",
        "Milk was spoiled",
        "Very bad customer service",
        "Delivery was extremely late",
        "Worst shopping experience",
        "Completely disappointed",
        "Product was damaged",
        "Poor packaging and bad quality",
        "I hate this product",
        "Waste of money",
        "Very unhappy with my purchase",
        "Milk tasted horrible",
        "Received an expired product",
        "Customer support was useless",
        "Delivery never arrived",
        "Broken packaging",
        "Very frustrating experience",
        "Not satisfied with the service",
        "Product was not fresh",
        "Awful quality"
    ],

    "Neutral": [
        "Product was okay",
        "Average shopping experience",
        "Nothing special",
        "The product was delivered",
        "It was acceptable",
        "Normal quality",
        "Delivery was standard",
        "Neither good nor bad",
        "Product was as expected",
        "Regular shopping experience",
        "Quality was average",
        "It was fine",
        "Received my order today",
        "Packaging was ordinary",
        "Nothing unusual",
        "The milk was okay",
        "Standard service",
        "Average product",
        "No particular opinion",
        "It was a normal purchase"
    ]
}

# Convert dictionary into records
records = []

for sentiment, texts in reviews.items():

    for text in texts:

        records.append({
            "review": text,
            "sentiment": sentiment
        })

df = pd.DataFrame(records)

# Text cleaning
def clean_text(text):

    text = str(text).lower()

    text = re.sub(
        r"[^a-z0-9\s]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


df["clean_review"] = (
    df["review"].apply(clean_text)
)

# NLP pipeline
model = Pipeline([

    (
        "tfidf",

        TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True
        )
    ),

    (
        "classifier",

        LogisticRegression(
            max_iter=1000,
            random_state=42
        )
    )
])

# Train model
model.fit(
    df["clean_review"],
    df["sentiment"]
)

# Separate illustrative test examples
test_reviews = [
    "Excellent fresh product and quick delivery",
    "Very happy with the quality",
    "Amazing packaging and great service",
    "I love the fresh milk",
    "Great product and fast delivery",

    "The milk was spoiled and horrible",
    "Terrible delivery and poor service",
    "Received a damaged product",
    "Very bad packaging",
    "Worst customer support",

    "The service was average",
    "Normal delivery experience",
    "The order was okay",
    "It was a standard purchase",
    "Nothing special about the product"
]

test_labels = (
    ["Positive"] * 5
    + ["Negative"] * 5
    + ["Neutral"] * 5
)

clean_test = [
    clean_text(text)
    for text in test_reviews
]

test_predictions = model.predict(clean_test)

print("\nNLP MODEL RESULTS")

print(
    "Accuracy:",
    round(
        accuracy_score(
            test_labels,
            test_predictions
        ) * 100,
        2
    ),
    "%"
)

print(
    classification_report(
        test_labels,
        test_predictions,
        zero_division=0
    )
)

# Extract vocabulary
vectorizer = model.named_steps["tfidf"]

vocabulary = (
    vectorizer.get_feature_names_out()
)

print("\nVOCABULARY SIZE:", len(vocabulary))

print("\nSAMPLE TOKENS:")
print(vocabulary[:20])

# Save training data
df.to_csv(
    DATA / "customer_reviews.csv",
    index=False
)

# Save evaluation results
evaluation = pd.DataFrame({
    "review": test_reviews,
    "actual": test_labels,
    "predicted": test_predictions
})

evaluation.to_csv(
    REPORTS / "sentiment_results.csv",
    index=False
)

# Save trained NLP pipeline
joblib.dump(
    model,
    MODELS / "sentiment_model.pkl"
)

print("\nNLP model trained successfully!")

# Interactive sentiment analyser
print("\nCUSTOMER SENTIMENT ANALYSER")
print("Type exit to stop")

while True:

    review = input("\nEnter customer review: ")

    if review.strip().lower() == "exit":
        break

    cleaned = clean_text(review)

    if not cleaned:
        print("Please enter a valid review.")
        continue

    vector = vectorizer.transform([cleaned])

    if vector.nnz == 0:
        print("No recognised vocabulary.")
        continue

    prediction = model.predict(
        [cleaned]
    )[0]

    probabilities = model.predict_proba(
        [cleaned]
    )[0]

    print("\nPredicted sentiment:", prediction)

    print("\nModel probabilities:")

    for label, probability in zip(
        model.classes_,
        probabilities
    ):

        print(
            f"{label}: {probability * 100:.2f}%"
        )