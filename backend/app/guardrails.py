import json
from fastapi import HTTPException
def check_dish_for_user(dish,user):
    diet=user['diet']; kind=dish['veg_type']
    if diet=='veg' and kind!='veg': raise HTTPException(422,'Diet restriction: vegetarian users can only add vegetarian dishes')
    if diet=='jain' and (kind!='veg' or not dish['jain_friendly']): raise HTTPException(422,'Diet restriction: dish is not Jain-friendly')
    if diet=='eggetarian' and kind=='nonveg': raise HTTPException(422,'Diet restriction: eggetarian users cannot add non-vegetarian dishes')
    blocked=set(json.loads(user['allergens'] or '[]')); found=blocked.intersection(json.loads(dish['allergens']) if isinstance(dish['allergens'],str) else dish['allergens'])
    if found: raise HTTPException(422,'Allergen restriction: dish contains '+', '.join(sorted(found)))
