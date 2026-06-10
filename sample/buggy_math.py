def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)

def is_palindrome(s):
    return s == s[::-1]

def find_max(numbers):
    max_val = numbers[0]
    for n in numbers:
        if n > max_val:
            max_val = n
    return max_val

def celsius_to_fahrenheit(c):
    return c * 9 / 5 + 32 