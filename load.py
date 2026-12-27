import pandas as pd
dishes=pd.read_csv('dishes.csv')
restaurants=pd.read_csv('restaurants.csv')
dishes=dishes.fillna('')
unique_allergens=set()
for i in dishes['allergens']:
    i=i.split(";")
    for allergen in i:
        unique_allergens.add(allergen)
allergen_dishes={}
for index,row in dishes.iterrows():
    for allergen in row["allergens"].split(";"):
        if allergen:
            if allergen in allergen_dishes:
                allergen_dishes[allergen].add(row["id"])
            else:
                allergen_dishes[allergen]=set()
                
                allergen_dishes[allergen].add(row["id"])

    