# import random
# import time

# def generate_driver_data():
#     while True:
#         speed = random.randint(20, 120)  # km/h
#         acceleration = random.uniform(-3, 3)  # sudden brake or acceleration
#         yield {
#             "speed": speed,
#             "acceleration": acceleration,
#             "aggressive": speed > 90 or abs(acceleration) > 2
#         }
#         time.sleep(1)
# telemetry_simulator.py
import random
import time
from datetime import datetime

class TelemetrySimulator:
    def __init__(self):
        self.vehicle_data = {}
        
    def generate_vehicle_telemetry(self, track_id, detections):
        """Generate simulated telemetry data for a vehicle"""
        current_time = datetime.now()
        
        # Find the detection for this track_id
        vehicle_detection = None
        for detection in detections:
            if detection['track_id'] == track_id:
                vehicle_detection = detection
                break
        
        if track_id not in self.vehicle_data:
            # Initialize new vehicle
            self.vehicle_data[track_id] = {
                'first_seen': current_time,
                'total_violations': 0,
                'max_speed': 0,
                'behavior_score': 100
            }
        
        vehicle = self.vehicle_data[track_id]
        
        # Generate realistic telemetry data
        speed = random.uniform(0, 120)
        acceleration = random.uniform(-3, 3)
        
        # Update max speed
        vehicle['max_speed'] = max(vehicle['max_speed'], speed)
        
        # Generate some random issues occasionally
        engine_status = 'normal'
        if random.random() < 0.05:  # 5% chance of issue
            engine_status = random.choice(['overheating', 'low_oil', 'maintenance_required'])
        
        telemetry = {
            'vehicle_id': track_id,
            'timestamp': current_time.isoformat(),
            'speed': speed,
            'acceleration': acceleration,
            'engine_status': engine_status,
            'location': {
                'x': random.uniform(12.8, 13.2) if vehicle_detection else 0,
                'y': random.uniform(77.5, 77.9) if vehicle_detection else 0
            },
            'class': vehicle_detection['class_name'] if vehicle_detection else 'unknown'
        }
        
        return telemetry
    
    def update_behavior_score(self, track_id, violations):
        """Update driver behavior score based on violations"""
        if track_id not in self.vehicle_data:
            return 100
            
        vehicle = self.vehicle_data[track_id]
        
        # Deduct points for violations
        for violation in violations:
            if violation['track_id'] == track_id:
                if violation['type'] == 'speeding':
                    vehicle['behavior_score'] -= 10
                    vehicle['total_violations'] += 1
                # Add more violation types here
        
        # Ensure score doesn't go below 0
        vehicle['behavior_score'] = max(0, vehicle['behavior_score'])
        
        return vehicle['behavior_score']
    
    def get_vehicle_summary(self, track_id):
        """Get summary for a specific vehicle"""
        if track_id in self.vehicle_data:
            return self.vehicle_data[track_id]
        return None
    
    def get_all_vehicles(self):
        """Get data for all tracked vehicles"""
        return self.vehicle_data