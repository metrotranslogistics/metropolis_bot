from datetime import datetime
from fastapi import FastAPI
from pydantic import BaseModel


app = FastAPI()
offers_db = []


class Offer(BaseModel):
    cargo_id: int
    driver_chat_id: int
    driver_name: str | None = None
    driver_username: str | None = None
    price: float
    currency: str = "GEL"
    received_at: str | None = None


@app.post("/offers")
def save_offer(offer: Offer):
    data = offer.model_dump()
    data["saved_at"] = datetime.now().isoformat()

    offers_db.append(data)

    print("NEW OFFER RECEIVED:")
    print(data)

    return {
        "ok": True,
        "message": "Offer saved",
        "offer": data
    }


@app.get("/offers")
def get_offers():
    return offers_db
