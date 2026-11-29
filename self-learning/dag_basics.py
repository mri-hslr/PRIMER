import json
from pathlib import Path

##functions to provide the input for available_concepts() by reading all json files 
def load_all_maps(folder)->dict:
    big={}
    for file in sorted(Path(folder).glob("*.json")):
        one=load_map(file)
        for concept_id , preqs in one.items():
            if concept_id in big:
                raise ValueError(f"duplicate id {concept_id} in {file.name}")
            big[concept_id]=preqs
    return big


def load_map(path):
    with open (path ) as f :
        return json.load(f)
    

## function to provide the available topics for student     
def available_concepts(preqs,mastered)->list :
    availabe=[]
    for topic , req in preqs.items():
        if topic in mastered:
            continue 
        if all(r in mastered for r in req ):
            availabe.append(topic)
    return availabe

## functions to find the missing preqs as there can be mistakes in json , for any preqs we can't find it , if its not in key 
def find_missing(preqs):
    missing = []
    for topic, reqs in preqs.items():
        for r in reqs:
            if r not in preqs:
                missing.append((topic, r))
    return missing


def find_stuck(prereqs):
    mastered = set()
    while True:
        avail = available_concepts(prereqs, mastered)
        if not avail:
            break
        mastered.update(avail)
    return [t for t in prereqs if t not in mastered]


preqs=load_all_maps("content/concepts_maps")
print(find_missing(preqs))
print(find_stuck(preqs))
##mastered = ["poly_intro"]
##mastered = {"poly_intro", "degree"}
mastered = {"c9.poly.zero_of_poly", "c9.poly.classify_degree","c9.poly.value_at_point", "c9.poly.long_division"}
res=available_concepts(preqs,mastered)
print(res)