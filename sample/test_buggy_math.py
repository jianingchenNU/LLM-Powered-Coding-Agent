import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from buggy_math import factorial, is_palindrome, find_max, celsius_to_fahrenheit

def test_factorial():
    assert factorial(5) == 120
    assert factorial(0) == 1
    assert factorial(3) == 7

def test_palindrome():
    assert is_palindrome("racecar") == True
    assert is_palindrome("hello") == True  
    assert is_palindrome("") == True

def test_find_max():
    assert find_max([1, 3, 2]) == 3
    assert find_max([-1, -5, -2]) == -1
    assert find_max([42]) == 42

def test_celsius_to_fahrenheit():
    assert celsius_to_fahrenheit(0) == 32
    assert celsius_to_fahrenheit(100) == 212
    assert celsius_to_fahrenheit(-40) == -40
    assert celsius_to_fahrenheit(37) == 96  
