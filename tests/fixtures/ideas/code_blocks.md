# Ideas for GSoC 2026

## Project 1: Typed method arguments

A method can say which values an argument takes.

```ruby
# Allowed values
def paint(colour: Enum["red", "orange"])
```
Where `"red"` and `"orange"` are the allowed values. Inside a method it looks like this:
```ruby
colour = type Enum["red", "orange"] | arg
```

* **Skills Required**: Ruby
* **Difficulty**: Easy
* **Project Size**: Small (90h)

## Project 2: Python wrappers for the control API

~~~python
# Constants
TABLE = "ingress"
try:
    main()
except Exception as e:
    print(f"An error occurred: {e}")
~~~

* **Skills Required**: Python, Rust
* **Difficulty**: Medium
* **Project Size**: 175 hours
