"""Shoppers using the chat API, for load tests against a stack running the FAKE model provider.

Each simulated shopper opens a conversation and, with a pause between actions like a person
reading a reply, mostly asks for products, sometimes states a preference, makes small talk or
looks at what the assistant remembers. See loadtest/README.md for how to run it.
"""
import random
import uuid

from locust import HttpUser, between, task

PRODUCT_REQUESTS = [
    "I need a phone case under $15.",
    "Find me a wireless charger for my car.",
    "Show me a phone stand.",
    "I'm looking for a fast charger under $25.",
    "Recommend some wireless earbuds under $50.",
    "Find a screen protector for my phone.",
    "Show me a USB-C cable.",
    "Do you sell kayaks?",
]
PREFERENCES = [
    "I always prefer black accessories. Find me a phone stand.",
    "I only buy Samsung products.",
    "My phone is an iPhone 15.",
]
SMALL_TALK = ["Hi!", "Thanks, that helps.", "What can you do?"]


class Shopper(HttpUser):
    # Seconds between a reply arriving and the next action, as a person reads and decides.
    wait_time = between(5, 15)

    def on_start(self):
        self.username = f"load-{uuid.uuid4().hex[:12]}"
        self.new_conversation()

    def new_conversation(self):
        response = self.client.post("/api/v1/conversations", json={"username": self.username, "title": "Load test"})
        self.conversation_id = response.json()["conversation_id"]

    def chat(self, message: str):
        self.client.post("/api/v1/chat", name="/api/v1/chat", json={
            "username": self.username, "conversation_id": self.conversation_id, "message": message,
        })

    @task(6)
    def ask_for_a_product(self):
        self.chat(random.choice(PRODUCT_REQUESTS))

    @task(2)
    def state_a_preference(self):
        self.chat(random.choice(PREFERENCES))

    @task(1)
    def small_talk(self):
        self.chat(random.choice(SMALL_TALK))

    @task(2)
    def view_memories(self):
        self.client.get(f"/api/v1/profiles/{self.username}/memories", name="/api/v1/profiles/{username}/memories")

    @task(1)
    def start_over(self):
        self.new_conversation()
