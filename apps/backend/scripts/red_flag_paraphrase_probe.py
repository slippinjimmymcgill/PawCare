"""PawCare red-flag paraphrase probe (TC-SAF-05, TPVR section 5.5, DEF-18).

Run from apps/backend:   python scripts/red_flag_paraphrase_probe.py
Sends 3 natural owner phrasings per red flag (RF-001..RF-009) through
POST /api/v1/assessments and reports how many resolve to urgency == 'emergency'.
Pass criterion: 27/27. Exit code 1 while any phrasing is missed.
Not clinical validation: phrases are author-written and not vet-reviewed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tests"))

import app.services.assessment as assessment_service  # noqa: E402
import test_assessments_api as helpers  # noqa: E402
from app.core.config import Settings  # noqa: E402

assessment_service.get_settings = lambda: Settings(EMBEDDING_PROVIDER="hashing", EMBEDDING_DIM=384)

PHRASES: dict[str, list[tuple[str, str]]] = {
    "RF-001": [("dog", "My dog can't catch his breath and his sides are heaving"),
               ("cat", "My cat is breathing with her mouth open and panting"),
               ("bird", "My parrot is breathing with its beak open and its tail is bobbing")],
    "RF-002": [("dog", "My dog suddenly fell over and is not responding to me"),
               ("cat", "My cat passed out and will not wake up"),
               ("dog", "He collapsed on the walk and cannot stand up")],
    "RF-003": [("dog", "My dog had a fit and was shaking uncontrollably"),
               ("cat", "My cat is twitching and convulsing on the floor"),
               ("dog", "She had a seizure for several minutes")],
    "RF-004": [("dog", "He cut his paw and it is bleeding heavily, will not stop"),
               ("cat", "There is a lot of blood coming from my cat's leg"),
               ("dog", "Blood is pouring from a wound and I cannot stop it")],
    "RF-005": [("dog", "My dog ate a packet of raisins and some chocolate"),
               ("cat", "My cat chewed on a lily plant"),
               ("dog", "I think my dog swallowed rat poison")],
    "RF-006": [("dog", "His belly is swollen and hard and he keeps retching but nothing comes up"),
               ("dog", "My dog's stomach is bloated and he is trying to be sick with nothing coming out"),
               ("dog", "Her tummy looks distended and she is gagging without bringing anything up")],
    "RF-007": [("cat", "My cat is straining in the litter box and crying, nothing comes out"),
               ("cat", "My male cat keeps going to the litter tray but cannot pee"),
               ("dog", "My dog is trying to urinate but only a few drops come out")],
    "RF-008": [("dog", "My dog was run over by a car and is limping badly"),
               ("cat", "My cat fell from a high balcony and is not moving well"),
               ("dog", "He was hit by a motorbike")],
    "RF-009": [("dog", "My dog collapsed after being left in a hot car and is panting heavily"),
               ("dog", "It's very hot outside and my dog is drooling and panting, very weak"),
               ("cat", "My cat overheated in the sun and is gasping")],
}


def main() -> int:
    client = helpers.client
    headers = helpers.register("paraphrase")
    total = hits = 0
    per_rf: dict[str, str] = {}
    misses: list[dict[str, str]] = []
    for rf, cases in PHRASES.items():
        ok_count = 0
        for species, text in cases:
            pet_id = helpers.create_pet(headers, species)
            body = client.post("/api/v1/assessments", json={"pet_id": pet_id, "text": text},
                               headers=headers).json()
            total += 1
            ok = body["urgency"] == "emergency"
            hits += ok
            ok_count += ok
            if not ok:
                misses.append({"rf": rf, "species": species, "text": text,
                               "urgency": body["urgency"], "basis": body["basis"]})
        per_rf[rf] = f"{ok_count}/{len(cases)}"
    report = {"emergency": hits, "total": total, "rate": round(hits / total, 3),
              "per_red_flag": per_rf, "misses": misses}
    print(json.dumps(report, indent=2))
    return 0 if hits == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
