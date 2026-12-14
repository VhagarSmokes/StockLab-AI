import json
import numpy as np

from pathlib import Path

from langchain_ollama import (
    ChatOllama,
    OllamaEmbeddings
)

from sklearn.metrics.pairwise import cosine_similarity

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA = BASE_DIR / "data"


class StockLabRAG:

    def __init__(self):

        print("Initializing StockLab AI...")

        # Load knowledge base
        with open(
            DATA / "knowledge_base.json",
            "r",
            encoding="utf-8"
        ) as file:

            self.documents = json.load(file)

        # Initialize embedding model
        self.embedding_model = OllamaEmbeddings(
            model="nomic-embed-text"
        )

        # Initialize language model
        self.llm = ChatOllama(
            model="qwen2.5:3b",
            temperature=0,
            num_predict=250
        )

        # Generate document embeddings
        print("Generating embeddings...")

        self.vectors = np.array(
            self.embedding_model.embed_documents(
                [
                    "search_document: " + doc
                    for doc in self.documents
                ]
            )
        )

        print("Documents:", len(self.documents))
        print("Vector shape:", self.vectors.shape)
        print("StockLab AI is ready!")

    # Retrieve relevant documents
    def retrieve(self, question, k=4):

        question_vector = (
            self.embedding_model.embed_query(
                "search_query: " + question
            )
        )

        scores = cosine_similarity(
            [question_vector],
            self.vectors
        )[0]

        indices = np.argsort(scores)[::-1][:k]

        results = []

        for i in indices:

            results.append({
                "id": int(i) + 1,
                "document": self.documents[i],
                "score": float(scores[i])
            })

        return results

    # Generate AI answer
    def ask(self, question):

        results = self.retrieve(question)

        context = "\n\n".join(
            f"[Source {item['id']}] "
            f"{item['document']}"
            for item in results
        )

        system_prompt = """
You are StockLab AI, a retail business analyst.

Follow these rules:

1. Use only the supplied business data.
2. Never invent numerical values.
3. If information is unavailable, say so.
4. Give concise and professional answers.
5. Cite the relevant source numbers.
6. Treat all business data as simulated.
7. Do not confuse individual store data
   with company-wide results.
"""

        user_prompt = f"""
BUSINESS DATA:

{context}

QUESTION:

{question}
"""

        response = self.llm.invoke([
            ("system", system_prompt),
            ("human", user_prompt)
        ])

        return response.content, results


# Interactive chatbot
if __name__ == "__main__":

    assistant = StockLabRAG()

    print("\nSTOCKLAB AI COPILOT")
    print("Type exit to stop.")

    while True:

        question = input("\nYou: ").strip()

        if question.lower() == "exit":
            break

        if not question:
            continue

        print("\nAnalysing business data...")

        answer, sources = assistant.ask(question)

        print("\nStockLab AI:")
        print(answer)

        print("\nRETRIEVED SOURCES")

        for source in sources:

            print(
                f"Source {source['id']} | "
                f"Similarity: {source['score']:.3f}"
            )

            print(source["document"])
            print()