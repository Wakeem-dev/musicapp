import random
from collections import Counter as counter


is_shuffle = False
queue = ['The Long Faces - Jane! (Lyrics)', "Rihanna - Don't Stop The Music", 'Loser, Baby', 'liana flores - rises the moon (official music video)', 
                'beabadoobee - the perfect pair (Official Audio)', 'Olivia Dean - So Easy (To Fall In Love)', "Steven Universe - It's Over, Isn't It? - Male Cover (Caleb Hyles)", 
                '"It\'s Over, Isn\'t It?" | Steven Universe | Cartoon Network', 'recently,', 'The Red Means I Love You - Madds Buckley', 
                'Steven Universe Official Soundtrack | Stronger Than You | Cartoon Network', 'Zak Azoury - Medusa [OFFICIAL LYRIC VIDEO]', 'Love In A Bottle', 
                'Laufey - I Wish You Love (Official Audio)']

shuffled_queue = []
shuffled_queue_values = {}

def start_queue( queue, index):
    global shuffled_queue
    shuffled_queue = queue
    if is_shuffle: #check if shuffle is enabled
            shuffle() #call shuffle function to shuffle the queue
            return            

    else:
        queue = queue

def shuffle():
    global shuffled_queue, shuffled_queue_values, queue

    """if not shuffled_queue_values:   #if shuffle queue values were not made yet, make them here

        for song in queue:
            shuffled_queue_values[song] = random.randint(800, 1000)  # Assign a value between 800 and 1000 for that songs weight. they're all high since the list hasn't been made yet

        shuffled_queue_copy = shuffled_queue_values.copy() #make copy to not ruin original

        #shuffled_queue = random.choices(songs, weights=weights, k=5) # commented out because random.choices() can select duplicates and i dnt want that

        #shuffled_queue = random.sample(songs, weights=weights, k=5) # add 5 songs to the shuffled queue based on their weights. random.sample() selects random elements WITHOUT duplicates, unlike random.choices() which can select the same element multiple times (poopie random.choices())
        #above line is commented out because random.sample() does not support weights which is stupid as hell like why not when random.choices() supports weight but random.choices() can have duplicates but random.samples doesn't get duplicates but it also can't use weights like why not

        #shuffled_queue = np.random.choice(songs, size=5, replace=False, ) # commented out because i just realized that np.random.choice() needs the weights to be normalized into exactly 1 and i'd rather just do my own thing cuz mine cooler i guess idk plus i get to d omore 
        
        
        for i in range(5): #add 5 songs to the shuffled queue based on their weights 
            #remake the songs and weights lists each time to account for the fact that the shuffled_queue_copy is being modified each time a song is added to the shuffled_queue i prob could have done this better by the other thing i was doing but i dont feel like trying that and im already coding this so ima stick with this for now
            songs = list(shuffled_queue_copy.keys())
            weights = list(shuffled_queue_copy.values())

            shuffled_queue.append(random.choices(songs, weights=weights, k=1)[0])

            del shuffled_queue_copy[shuffled_queue[-1]] #remove the song that was just added to the shuffled queue from the copy so it can't be selected again"""
            
    if not shuffled_queue_values:   #if shuffle queue values were not made yet, make them here

        for song in queue:
            shuffled_queue_values[song] = random.randint(800, 1000)  # Assign a value between 800 and 1000 for that songs weight. they're all high since the list hasn't been made yet

    else: #if shuffle queue values were already made, update them here

        for song, weight in shuffled_queue_values.items():
            if shuffled_queue_values[song] == 0: #if the song was set to zero after last shuffle, set it between 1 and 100 for this shuffle so that it can be selected again
                shuffled_queue_values[song] = random.randint(1, 100) 

            if shuffled_queue_values[song] >


        for song in shuffled_queue:
            shuffled_queue_values[song] = 0 # make it zero so that it can't be selected again in the next shuffle


        
    shuffled_queue_copy = shuffled_queue_values.copy() #make copy to not ruin original

    for i in range(5): #add 5 songs to the shuffled queue based on their weights 
        #remake the songs and weights lists each time to account for the fact that the shuffled_queue_copy is being modified each time a song is added to the shuffled_queue i prob could have done this better by the other thing i was doing but i dont feel like trying that and im already coding this so ima stick with this for now
        songs = list(shuffled_queue_copy.keys())
        weights = list(shuffled_queue_copy.values())

        shuffled_queue.append(random.choices(songs, weights=weights, k=1)[0])

        del shuffled_queue_copy[shuffled_queue[-1]] #remove the song that was just added to the shuffled queue from the copy so it can't be selected again


                

    print(f"\nshuffled tracks: {shuffled_queue} \n\n\nsongs and weights: {shuffled_queue_values}")

def play_next():
    if shuffled_queue and is_shuffle:
        print(f"shuffled: {shuffled_queue}")
    elif queue:
        print(f"regular: {queue}")

if __name__ == "__main__":
    shuffle()