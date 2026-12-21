import os

from mistralai.client import Mistral

client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])

response = client.chat.complete(
    model="mistral-small-latest",
    messages=[
        {
            "role": "user",
            "content": "Was ist ein Lagerbestand? Antworte in einem Satz.",
        },
    ],
)

print(response.choices[0].message.content)
