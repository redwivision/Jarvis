import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audio.wake import wait_for_wake_word
import time

def test_wake_word_20_times():
    print("="*50)
    print(" JARVIS 20/20 WAKE TEST ")
    print(" Say 'Hey Jarvis' 20 times to validate 100% accuracy.")
    print("="*50)
    
    success_count = 0
    for i in range(1, 21):
        print(f"\n[Test {i}/20] Please say 'Hey Jarvis'...")
        start_time = time.time()
        
        # This blocks until detected
        if wait_for_wake_word():
            # Calculate latency roughly
            success_count += 1
            print(f"✅ Success {success_count}/20")
            time.sleep(2) # Give speaker a 2 second break before the next trial
            
    print("\n" + "="*50)
    if success_count == 20:
        print("🎉 PASSED: 20/20 Wake Detections!")
    else:
        print(f"⚠️ FAILED: {success_count}/20 Detections.")

if __name__ == "__main__":
    test_wake_word_20_times()
