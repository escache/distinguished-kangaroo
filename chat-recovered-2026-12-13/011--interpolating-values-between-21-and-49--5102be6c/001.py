# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Interpolating Values between 21 and 49
# Conversation ID: 5102be6c-f964-4f9b-a69b-b20ed76f1a48
# Created: 2023-06-21T15:50:38.773397+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0218--interpolating-values-between-21-and-49--5102be6c-f964-4f9b-a69b-b20ed76f1a48/013.py  SHA256: 6db8897dbd73f7bb25b447fc4ec3f52f4c45bd8156e8bf6908cfdaf8145c765a
import random
import operator
import math
import numpy as np
from deap import base, creator, tools, gp, algorithms

# Define the sequence
sequence = [1, 3, 7, 8, 21, 49, 76, 224, 467, 514, 1155, 2683, 5216, 10544, 26867, 51510, 95823, 198669, 357535, 863317, 1811764, 3007503, 5598802, 14428676, 33185509, 54538862, 111949941, 227634408, 400708894, 1033162084, 2102388551, 3093472814, 7137437912, 14133072157, 20112871792, 42387769980, 100251560595, 146971536592, 323724968937, 1003651412950, 1458252205147, 2895374552463, 7409811047825, 15404761757071, 19996463086597, 51408670348612, 119666659114170, 191206974700443, 409118905032525, 611140496167764, 2058769515153876, 4216495639600700, 6763683971478124, 9974455244496707, 30045390491869460, 44218742292676575, 138245758910846492, 199976667976342049, 525070384258266191, 1135041350219496382, 1425787542618654982, 3908372542507822062, 8993229949524469768, 17799667357578236628, 30568377312064202855]

# Define the symbolic regression problem
def evaluate(individual):
    func = gp.compile(expr=individual, pset=pset)
    errors = [(func(i) - sequence[i])**2 for i in range(len(sequence))]
    return sum(errors),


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

# Define the fitness and individual
creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
creator.create("Individual", gp.PrimitiveTree, fitness=creator.FitnessMin)

# Initialize the toolbox
toolbox = base.Toolbox()
toolbox.register("expr", gp.genHalfAndHalf, pset=pset, min_=1, max_=3)
toolbox.register("individual", tools.initIterate, creator.Individual, toolbox.expr)
toolbox.register("population", tools.initRepeat, list, toolbox.individual)

# Register the necessary operators and functions
toolbox.register("evaluate", evaluate)
toolbox.register("select", tools.selTournament, tournsize=3)
toolbox.register("mate", gp.cxOnePoint)
toolbox.register("expr_mut", gp.genFull, min_=0, max_=2)
toolbox.register("mutate", gp.mutUniform, expr=toolbox.expr_mut, pset=pset)

# Set up the statistics and hall of fame
stats = tools.Statistics(lambda ind: ind.fitness.values)
stats.register("avg", np.mean)
stats.register("std", np.std)
stats.register("min", np.min)
stats.register("max", np.max)
hall_of_fame = tools.HallOfFame(maxsize=1)

# Run the evolutionary algorithm
population = toolbox.population(n=100)
population, logbook = algorithms.eaSimple(population, toolbox, cxpb=0.5, mutpb=0.2, ngen=50, stats=stats, halloffame=hall_of_fame)

# Print the best individual (mathematical expression)
best_individual = hall_of_fame[0]
best_func = toolbox.compile(expr=best_individual)
print("Best Individual:", best_individual)
print("Best Expression:", best_func)

# Generate predictions for the next term
next_term = best_func(len(sequence))
print("Predicted Next Term:", next_term)
