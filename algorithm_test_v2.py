import random

is_shuffle = True
queue = [
    'The Long Faces - Jane! (Lyrics)', 
    "Rihanna - Don't Stop The Music", 
    'Loser, Baby', 
    'liana flores - rises the moon (official music video)', 
    'beabadoobee - the perfect pair (Official Audio)', 
    'Olivia Dean - So Easy (To Fall In Love)', 
    "Steven Universe - It's Over, Isn't It? - Male Cover (Caleb Hyles)", 
    '"It\'s Over, Isn\'t It?" | Steven Universe | Cartoon Network', 
    'recently,', 
    'The Red Means I Love You - Madds Buckley', 
    'Steven Universe Official Soundtrack | Stronger Than You | Cartoon Network', 
    'Zak Azoury - Medusa [OFFICIAL LYRIC VIDEO]', 
    'Love In A Bottle', 
    'Laufey - I Wish You Love (Official Audio)'
]

shuffled_queue = []
# 2D List structure: [ [song_name, weight, turns_since_played], ... ]
track_data = []

def init_track_data(song_list):
    """Populates the 2D list with initial high weights and high 'last played' values."""
    global track_data
    track_data = []
    for song in song_list:
        initial_weight = random.randint(800, 1000)
        turns_since_played = 10  # High starting number means "hasn't been played in a while"
        track_data.append([song, initial_weight, turns_since_played])

def update_weights():
    """Recalculates every song's weight based on how many shuffles ago it was played."""
    for track in track_data:
        turns = track[2]
        
        if turns == 0:
            # Just played in the previous batch -> 0 weight so it won't repeat immediately
            track[1] = 0
        elif turns == 1:
            # Played 1 batch ago -> low chance to return
            track[1] = random.randint(50, 150)
        elif turns == 2:
            # Played 2 batches ago -> medium chance
            track[1] = random.randint(300, 500)
        else:
            # 3+ batches ago -> back to full freshness weight
            track[1] = random.randint(800, 1000)

def shuffle(batch_size=5):
    global shuffled_queue, track_data, hi
    
    # 1. Initialize 2D list if it hasn't been built yet
    if not track_data:
        init_track_data(queue)
    else:
        # Update weights based on the 'turns_since_played' column before picking
        update_weights()

    # Clear the old batch so it doesn't infinitely grow
    shuffled_queue = []
    
    # Work with a shallow copy of the 2D list so we can remove picked items without losing data
    available_tracks = [track for track in track_data]

    for _ in range(min(batch_size, len(available_tracks))):
        # Extract just the weights (column index 1)
        weights = [track[1] for track in available_tracks]
        
        # Fallback if all remaining tracks have 0 weight
        if sum(weights) == 0:
            chosen_track = random.choice(available_tracks)
        else:
            chosen_track = random.choices(available_tracks, weights=weights, k=1)[0]
        
        # Add song name (index 0) to the active queue
        shuffled_queue.append(chosen_track[0])
        
        # Remove from temporary pool so we don't pick duplicates in this batch
        available_tracks.remove(chosen_track)

    # 2. Update the 'turns_since_played' counter (column index 2) for the next shuffle
    for track in track_data:
        if track[0] in shuffled_queue:
            track[2] = 0   # Reset counter because it was just picked
        else:
            track[2] += 1  # Increment counter because it was skipped

    # --- Debug Output ---
    if hi ==1:
        print("\n--- NEW SHUFFLED BATCH ---")
        for i, song in enumerate(shuffled_queue, 1):
            print(f"{i}. {song}")
            
        print("\n--- 2D LIST STATE [Song, Weight, Turns Ago] ---")
        for track in track_data:
            print(f"Weight: {track[1]:<4} | Turns Ago: {track[2]:<2} | {track[0][:35]}")

    elif hi == 2:
        print("\n--- NEW SHUFFLED BATCH ---")
        for i, song in enumerate(shuffled_queue, 1):
            print(f"{i}. {song}")

if __name__ == "__main__":
    hi = int(input("hi"))
    if hi==1:
        for i in range(10): 
            print(f"\n=== SHUFFLE RUN {i + 1} ===")
            shuffle()
    elif hi==2:
        for i in range(10): 
            print(f"\n=== SHUFFLE RUN {i + 1} ===")
            shuffle()
