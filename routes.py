from fastapi import APIRouter, HTTPException
from pymongo import MongoClient
from bson import ObjectId
from models import (
    UserProfile,
    Portfolio,
    SIPCalculator,
    RecommendationRequest,
    LoginUser
)
from pydantic import BaseModel
import requests


# =========================================================
# USER MODEL
# =========================================================

class User(BaseModel):
    email: str
    password: str


router = APIRouter()


# =========================================================
# MONGODB
# =========================================================

client = MongoClient("mongodb://localhost:27017")

db = client["mutualfund_db"]


# =========================================================
# SEARCH MUTUAL FUND
# =========================================================

@router.get("/fund/search")
def search_fund(name: str):

    try:

        response = requests.get(
            "https://api.mfapi.in/mf/search",
            params={
                "q": name
            },
            timeout=10
        )

        if response.status_code != 200:

            raise HTTPException(
                status_code=500,
                detail="Unable to search mutual funds"
            )

        data = response.json()

        return {
            "results": data
        }

    except HTTPException:
        raise

    except Exception as e:

        print(
            "FUND SEARCH ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail="Fund search failed"
        )


# =========================================================
# LIVE FUND DATA + NAV HISTORY
# =========================================================

@router.get("/fund/{scheme_code}")
def get_live_fund_data(scheme_code: str):

    try:

        # -------------------------------------------------
        # FETCH FUND DATA FROM MFAPI
        # -------------------------------------------------

        url = f"https://api.mfapi.in/mf/{scheme_code}"

        response = requests.get(
            url,
            timeout=10
        )

        # -------------------------------------------------
        # CHECK RESPONSE
        # -------------------------------------------------

        if response.status_code != 200:

            raise HTTPException(
                status_code=404,
                detail="Fund data not found"
            )

        data = response.json()

        # -------------------------------------------------
        # CHECK NAV DATA
        # -------------------------------------------------

        if not data.get("data"):

            raise HTTPException(
                status_code=404,
                detail="No NAV data available"
            )

        # -------------------------------------------------
        # LATEST NAV
        # -------------------------------------------------

        latest_nav = data["data"][0]

        # -------------------------------------------------
        # NAV HISTORY
        # GET LATEST 30 RECORDS
        # -------------------------------------------------

        nav_history = []

        for item in data["data"][:30]:

            try:

                nav_value = float(
                    item.get("nav")
                )

                nav_history.append({
                    "date": item.get("date"),
                    "nav": nav_value
                })

            except (
                TypeError,
                ValueError
            ):

                continue

        # -------------------------------------------------
        # REVERSE HISTORY
        # OLDEST → NEWEST
        # -------------------------------------------------

        nav_history.reverse()

        # -------------------------------------------------
        # FUND INFORMATION
        # -------------------------------------------------

        meta = data.get(
            "meta",
            {}
        )

        # -------------------------------------------------
        # RETURN DATA
        # -------------------------------------------------

        return {

            "scheme_code": scheme_code,

            "fund_name": meta.get(
                "scheme_name"
            ),

            "fund_house": meta.get(
                "fund_house"
            ),

            "scheme_category": meta.get(
                "scheme_category"
            ),

            "scheme_type": meta.get(
                "scheme_type"
            ),

            "nav": latest_nav.get(
                "nav"
            ),

            "date": latest_nav.get(
                "date"
            ),

            "nav_history": nav_history
        }

    except HTTPException:

        raise

    except Exception as e:

        print(
            "LIVE FUND ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch live fund data"
        )


# =========================================================
# REGISTER
# =========================================================

@router.post("/register")
def register(user: User):

    try:

        existing_user = db.users.find_one({
            "email": user.email
        })

        if existing_user:

            return {
                "message": "User already exists"
            }

        db.users.insert_one({

            "email": user.email,

            "password": user.password

        })

        return {
            "message": "Registration Successful"
        }

    except Exception as e:

        print(
            "REGISTER ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# LOGIN
# =========================================================

@router.post("/login")
def login(user: LoginUser):

    try:

        existing_user = db.users.find_one({

            "email": user.email

        })

        if not existing_user:

            return {
                "message": "User not found"
            }

        if (
            existing_user["password"]
            != user.password
        ):

            return {
                "message": "Password Incorrect"
            }

        return {
            "message": "Login Successful"
        }

    except Exception as e:

        print(
            "LOGIN ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# SAVE PROFILE
# =========================================================

@router.post("/profile")
def save_profile(
    user_email: str,
    profile: UserProfile
):

    try:

        profile_data = profile.dict()

        profile_data["user_email"] = user_email

        existing_profile = db[
            "profiles"
        ].find_one({

            "user_email": user_email

        })

        if existing_profile:

            db["profiles"].update_one(

                {
                    "user_email": user_email
                },

                {
                    "$set": profile_data
                }

            )

            return {

                "message":
                    "Profile updated successfully"

            }

        else:

            db["profiles"].insert_one(
                profile_data
            )

            return {

                "message":
                    "Profile saved successfully"

            }

    except Exception as e:

        print(
            "PROFILE ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# GET PROFILE
# =========================================================

@router.get("/profile")
def get_profile(
    user_email: str
):

    try:

        profile = db[
            "profiles"
        ].find_one({

            "user_email": user_email

        })

        if not profile:

            raise HTTPException(
                status_code=404,
                detail="Financial profile not found"
            )

        profile["_id"] = str(
            profile["_id"]
        )

        return profile

    except HTTPException:

        raise

    except Exception as e:

        print(
            "GET PROFILE ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# SIP CALCULATOR
# =========================================================

@router.post("/sip-calculator")
def calculate_sip(
    data: SIPCalculator
):

    try:

        # -------------------------------------------------
        # GET INPUT VALUES
        # -------------------------------------------------

        monthly_investment = float(
            data.monthly_investment
        )

        annual_return = float(
            data.annual_return
        )

        investment_years = int(
            data.investment_years
        )

        # -------------------------------------------------
        # VALIDATION
        # -------------------------------------------------

        if monthly_investment <= 0:

            raise HTTPException(
                status_code=400,
                detail="Monthly investment must be greater than 0"
            )

        if annual_return < 0:

            raise HTTPException(
                status_code=400,
                detail="Annual return cannot be negative"
            )

        if investment_years <= 0:

            raise HTTPException(
                status_code=400,
                detail="Investment period must be greater than 0"
            )

        # -------------------------------------------------
        # SIP CALCULATION
        # -------------------------------------------------

        months = investment_years * 12

        monthly_rate = (
            annual_return / 12 / 100
        )

        if monthly_rate == 0:

            maturity_amount = (
                monthly_investment * months
            )

        else:

            maturity_amount = (

                monthly_investment

                *

                (
                    (
                        (1 + monthly_rate)
                        ** months
                        - 1
                    )
                    / monthly_rate
                )

                *

                (1 + monthly_rate)
            )

        # -------------------------------------------------
        # TOTAL INVESTMENT
        # -------------------------------------------------

        invested_amount = (
            monthly_investment * months
        )

        # -------------------------------------------------
        # ESTIMATED RETURNS
        # -------------------------------------------------

        estimated_returns = (
            maturity_amount
            - invested_amount
        )

        # -------------------------------------------------
        # RETURN RESULT
        # -------------------------------------------------

        return {

            "monthly_investment":
                monthly_investment,

            "annual_return":
                annual_return,

            "investment_years":
                investment_years,

            "invested_amount":
                round(
                    invested_amount,
                    2
                ),

            "estimated_returns":
                round(
                    estimated_returns,
                    2
                ),

            "maturity_amount":
                round(
                    maturity_amount,
                    2
                )
        }

    except HTTPException:

        raise

    except Exception as e:

        print(
            "SIP CALCULATOR ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# AI RECOMMENDATION
# =========================================================

@router.post("/recommend")
def recommend_funds(
    data: RecommendationRequest
):

    try:

        recommendations = []

        # =================================================
        # LOW RISK
        # =================================================

        if data.risk_level == "Low":

            if data.investment_period <= 3:

                recommendations = [

                    {
                        "fund_name":
                            "HDFC Short Term Debt Fund",

                        "fund_type":
                            "Debt Fund",

                        "risk":
                            "Low",

                        "reason":
                            "Suitable for lower-risk investors with a shorter investment period."
                    },

                    {
                        "fund_name":
                            "ICICI Prudential Short Term Fund",

                        "fund_type":
                            "Debt Fund",

                        "risk":
                            "Low",

                        "reason":
                            "Designed for investors looking for relatively lower-risk debt exposure."
                    }

                ]

            else:

                recommendations = [

                    {
                        "fund_name":
                            "HDFC Corporate Bond Fund",

                        "fund_type":
                            "Debt Fund",

                        "risk":
                            "Low",

                        "reason":
                            "A debt-oriented option for investors seeking lower-risk long-term allocation."
                    },

                    {
                        "fund_name":
                            "ICICI Prudential Bond Fund",

                        "fund_type":
                            "Debt Fund",

                        "risk":
                            "Low",

                        "reason":
                            "Suitable for a conservative investment approach."
                    }

                ]

        # =================================================
        # MODERATE RISK
        # =================================================

        elif data.risk_level == "Moderate":

            if data.investment_goal == "Retirement":

                recommendations = [

                    {
                        "fund_name":
                            "HDFC Balanced Advantage Fund",

                        "fund_type":
                            "Hybrid Fund",

                        "risk":
                            "Moderate",

                        "reason":
                            "Hybrid allocation can be considered for long-term retirement planning."
                    },

                    {
                        "fund_name":
                            "Parag Parikh Flexi Cap Fund",

                        "fund_type":
                            "Flexi Cap Fund",

                        "risk":
                            "Moderate",

                        "reason":
                            "Provides diversified equity exposure for long-term goals."
                    }

                ]

            else:

                recommendations = [

                    {
                        "fund_name":
                            "Parag Parikh Flexi Cap Fund",

                        "fund_type":
                            "Flexi Cap Fund",

                        "risk":
                            "Moderate",

                        "reason":
                            "Suitable for diversified long-term investment goals."
                    },

                    {
                        "fund_name":
                            "HDFC Balanced Advantage Fund",

                        "fund_type":
                            "Hybrid Fund",

                        "risk":
                            "Moderate",

                        "reason":
                            "Combines equity and debt-oriented allocation."
                    }

                ]

        # =================================================
        # HIGH RISK
        # =================================================

        elif data.risk_level == "High":

            if data.investment_period >= 5:

                recommendations = [

                    {
                        "fund_name":
                            "Motilal Oswal Midcap Fund",

                        "fund_type":
                            "Mid Cap Fund",

                        "risk":
                            "High",

                        "reason":
                            "Higher-risk equity exposure can be considered for longer investment periods."
                    },

                    {
                        "fund_name":
                            "Nippon India Small Cap Fund",

                        "fund_type":
                            "Small Cap Fund",

                        "risk":
                            "High",

                        "reason":
                            "Higher-risk equity category intended for investors with longer horizons."
                    }

                ]

            else:

                recommendations = [

                    {
                        "fund_name":
                            "Flexi Cap Fund",

                        "fund_type":
                            "Flexi Cap Fund",

                        "risk":
                            "High",

                        "reason":
                            "Provides diversified equity exposure while allowing allocation across market segments."
                    }

                ]

        else:

            raise HTTPException(
                status_code=400,
                detail="Invalid risk level"
            )

        return {

            "recommendations":
                recommendations

        }

    except HTTPException:

        raise

    except Exception as e:

        print(
            "RECOMMENDATION ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# ADD PORTFOLIO INVESTMENT
# =========================================================

@router.post("/portfolio")
def add_portfolio(
    portfolio: Portfolio,
    user_email: str
):

    try:

        investment = portfolio.dict()

        investment["user_email"] = user_email

        # -----------------------------------------
        # CALCULATE UNITS
        # -----------------------------------------

        amount = float(
            investment.get(
                "amount",
                0
            )
        )

        purchase_nav = float(
            investment.get(
                "purchase_nav",
                0
            )
        )

        if amount <= 0:

            raise HTTPException(
                status_code=400,
                detail="Investment amount must be greater than 0"
            )

        if purchase_nav <= 0:

            raise HTTPException(
                status_code=400,
                detail="Purchase NAV must be greater than 0"
            )

        units = (
            amount /
            purchase_nav
        )

        investment["units"] = round(
            units,
            6
        )

        # -----------------------------------------
        # SAVE INVESTMENT
        # -----------------------------------------

        result = db[
            "portfolio"
        ].insert_one(
            investment
        )

        return {

            "message":
                "Investment added successfully",

            "id":
                str(
                    result.inserted_id
                ),

            "units":
                round(
                    units,
                    6
                )
        }

    except HTTPException:

        raise

    except Exception as e:

        print(
            "ADD PORTFOLIO ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# GET PORTFOLIO + LIVE NAV + CURRENT VALUE
# =========================================================

@router.get("/portfolio")
def get_portfolio(
    user_email: str
):

    try:

        data = list(
            db["portfolio"].find(
                {
                    "user_email":
                        user_email
                }
            )
        )

        for item in data:

            # -------------------------------------------------
            # CONVERT OBJECT ID
            # -------------------------------------------------

            item["_id"] = str(
                item["_id"]
            )

            # -------------------------------------------------
            # DEFAULT VALUES
            # -------------------------------------------------

            item["current_nav"] = None

            item["nav_date"] = None

            item["current_value"] = None

            item["profit_loss"] = None

            item["profit_loss_percent"] = None

            # -------------------------------------------------
            # FUND NAME
            # -------------------------------------------------

            fund_name = item.get(
                "fund_name"
            )

            if not fund_name:

                continue

            try:

                # =================================================
                # SEARCH FUND
                # =================================================

                search_response = requests.get(

                    "https://api.mfapi.in/mf/search",

                    params={
                        "q": fund_name
                    },

                    timeout=10

                )

                if search_response.status_code != 200:

                    continue

                search_results = (
                    search_response.json()
                )

                if not search_results:

                    continue

                scheme_code = (

                    search_results[0].get(
                        "schemeCode"
                    )

                    or

                    search_results[0].get(
                        "scheme_code"
                    )

                )

                if not scheme_code:

                    continue

                # =================================================
                # GET LIVE FUND DATA
                # =================================================

                fund_response = requests.get(

                    f"https://api.mfapi.in/mf/{scheme_code}",

                    timeout=10

                )

                if fund_response.status_code != 200:

                    continue

                fund_data = (
                    fund_response.json()
                )

                if not fund_data.get("data"):

                    continue

                # =================================================
                # GET LATEST NAV
                # =================================================

                latest_nav = (
                    fund_data["data"][0]
                )

                current_nav = float(
                    latest_nav.get("nav")
                )

                item["current_nav"] = (
                    current_nav
                )

                item["nav_date"] = (
                    latest_nav.get("date")
                )

                # =================================================
                # INVESTMENT DATA
                # =================================================

                amount = float(
                    item.get(
                        "amount",
                        0
                    )
                )

                purchase_nav = float(
                    item.get(
                        "purchase_nav",
                        0
                    )
                )

                # =================================================
                # CALCULATE UNITS
                # =================================================

                if purchase_nav > 0:

                    units = (
                        amount /
                        purchase_nav
                    )

                    item["units"] = round(
                        units,
                        6
                    )

                    # =================================================
                    # CURRENT VALUE
                    # =================================================

                    current_value = (
                        units *
                        current_nav
                    )

                    item["current_value"] = round(
                        current_value,
                        2
                    )

                    # =================================================
                    # PROFIT / LOSS
                    # =================================================

                    profit_loss = (
                        current_value -
                        amount
                    )

                    item["profit_loss"] = round(
                        profit_loss,
                        2
                    )

                    # =================================================
                    # PROFIT / LOSS %
                    # =================================================

                    if amount > 0:

                        profit_loss_percent = (

                            profit_loss /
                            amount

                        ) * 100

                        item[
                            "profit_loss_percent"
                        ] = round(
                            profit_loss_percent,
                            2
                        )

            except Exception as fund_error:

                print(
                    "PORTFOLIO LIVE NAV ERROR:",
                    str(fund_error)
                )

                continue

        return data

    except Exception as e:

        print(
            "GET PORTFOLIO ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# =========================================================
# DELETE INVESTMENT
# =========================================================

@router.delete(
    "/portfolio/{portfolio_id}"
)
def delete_portfolio(
    portfolio_id: str,
    user_email: str
):

    try:

        result = db[
            "portfolio"
        ].delete_one({

            "_id":
                ObjectId(
                    portfolio_id
                ),

            "user_email":
                user_email

        })

        if result.deleted_count == 0:

            raise HTTPException(
                status_code=404,
                detail="Investment not found"
            )

        return {

            "message":
                "Investment deleted successfully!"

        }

    except HTTPException:

        raise

    except Exception as e:

        print(
            "DELETE PORTFOLIO ERROR:",
            str(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )