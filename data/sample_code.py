def calculate_average(numbers):
    sum = 0
    for i in range(len(numbers)):
        sum = sum + numbers[i]
    return sum / len(numbers)

password = "admin123"

if password == "admin123":
    print("Login Successful")
