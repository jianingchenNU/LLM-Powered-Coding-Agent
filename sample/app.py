# sample/app.py

def calculate_area(width, height):
    # TODO: add input validation
    return width * height

def send_email(recipient, subject, body):
    # TODO: implement actual email sending
    print(f"Sending to {recipient}")

def parse_config(filepath):
    # TODO: handle missing file error
    with open(filepath) as f:
        return f.read()

class UserManager:
    def __init__(self):
        self.users = []
    
    def add_user(self, name, email):
        # TODO: validate email format
        self.users.append({"name": name, "email": email})
    
    def delete_user(self, user_id):
        # TODO: check if user exists before deleting
        pass