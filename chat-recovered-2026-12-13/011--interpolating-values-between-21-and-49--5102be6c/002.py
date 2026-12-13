# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Interpolating Values between 21 and 49
# Conversation ID: 5102be6c-f964-4f9b-a69b-b20ed76f1a48
# Created: 2023-06-21T15:50:38.773397+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0218--interpolating-values-between-21-and-49--5102be6c-f964-4f9b-a69b-b20ed76f1a48/015.py  SHA256: 8774334512ecabc751034a32ccb675405683268c7652afb6f323ac31ff9fae0d
import random
import operator
import math
import numpy as np
from deap import base, creator, tools, gp, algorithms

# Define the sequence
sequence = [1, 3, 7, 8, 21, 49, 76, 224, 467, 514, 1155, 2683, 5216, 10544, 26867, 51510, 95823, 198669, 357535, 863317, 1811764, 3007503, 5598802, 14428676, 33185509, 54538862, 111949941, 227634408, 400708894, 1033162084, 2102388551, 3093472814, 7137437912, 14133072157, 20112871792, 42387769980, 100251560595, 146971536592, 323724968937, 1003651412950, 1458252205147, 2895374552463, 7409811047825, 15404761757071, 19996463086597, 51408670348612, 119666659114170, 191206974700443, 409118905032525, 611140496167764, 2058769515153876, 4216495639600700, 6763683971478124, 9974455244496707, 30045390491869460, 44218742292676575, 138245758910846492, 199976667976342049, 525070384258266191, 1135041350219496382, 1425787542618654982, 3908372542507822062, 8993229949524469768, 17799667357578236628, 30568377312064202855]

# Define the symbolic regression problem
def evaluate(individual):
    try:
        func = gp.compile(expr=individual, pset=pset)
        errors = [(func(i) - sequence[i])**2 for i in range(len(sequence))]
        return sum(errors),
    except ValueError:
        return float("inf"),  # Return a high fitness value in case of an error

# Define the primitive set
pset = gp.PrimitiveSet("MAIN", arity=1)
pset.addPrimitive(operator.add, arity=2)
pset.addPrimitive(operator.sub, arity=2)
pset.addPrimitive(operator.mul, arity=2)
pset.addPrimitive(operator.neg, arity=1)
pset.addPrimitive(math.cos, arity=1)
pset.addPrimitive(math.sin, arity=1)
pset.addPrimitive(math.exp, arity=1)
pset.addPrimitive(math.log, arity=1)
pset.addEphemeralConstant("rand", lambda: random.uniform(-10, 10))

# Rest of the code...
