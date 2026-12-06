from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")

db = client["mutualfund_db"]

users_collection = db["users"]
profiles_collection = db["profiles"]
portfolio_collection = db["portfolio"]
sip_collection = db["sip_calculations"]