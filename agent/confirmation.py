import re

def affirmation(text):
    return re.sub(r"[.!]+$","",text.strip().casefold()) in {
        "yes","yes confirm","yes, confirm","confirm","yes please","yes, place order","confirm again","haan","ha"}
def refusal(text):
    return re.sub(r"[.!]+$","",text.strip().casefold()) in {"no","not now","don't order","do not order","no thanks","nahi"}
