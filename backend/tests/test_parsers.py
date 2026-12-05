from __future__ import annotations

import pytest

from app.parsers.registry import registry

PYTHON_SOURCE = '''
import os
from app.models import User


class Greeter(BaseGreeter):
    """Says hello."""

    def __init__(self, name: str):
        self.name = name

    def greet(self, excited: bool = False) -> str:
        message = f"Hello {self.name}"
        return message + "!" if excited else message


def main() -> None:
    greeter = Greeter("world")
    print(greeter.greet(True))
'''

TYPESCRIPT_SOURCE = '''
import { fetchUser } from "./client";

export interface Props {
  id: number;
}

export class UserCard {
  constructor(private readonly id: number) {}

  render(): string {
    return `<div>${this.id}</div>`;
  }
}

export function loadUser(id: number, retries = 2) {
  return fetchUser(id).catch(() => null);
}
'''

JAVA_SOURCE = '''
package com.example;

import java.util.List;

public class UserService {
    private final UserRepository repository;

    public UserService(UserRepository repository) {
        this.repository = repository;
    }

    public List<User> findAll() {
        return repository.findAll();
    }
}
'''

GO_SOURCE = '''
package main

import "fmt"

type Service struct {
    name string
}

func (s *Service) Run() error {
    fmt.Println(s.name)
    return nil
}

func main() {
    service := &Service{name: "atlas"}
    service.Run()
}
'''

RUST_SOURCE = '''
use std::collections::HashMap;

pub struct Store {
    items: HashMap<String, i32>,
}

impl Store {
    pub fn new() -> Self {
        Store { items: HashMap::new() }
    }

    pub fn get(&self, key: &str) -> Option<i32> {
        self.items.get(key).copied()
    }
}
'''

PHP_SOURCE = '''<?php
namespace App\\Models;

use Illuminate\\Database\\Eloquent\\Model;

class User extends Model
{
    protected $table = 'users';

    public function posts()
    {
        return $this->hasMany(Post::class);
    }
}
'''

CASES = [
    ("python", "app/service.py", PYTHON_SOURCE, {"Greeter", "greet", "main"}),
    ("typescript", "src/UserCard.tsx", TYPESCRIPT_SOURCE, {"Props", "UserCard", "loadUser"}),
    ("java", "src/UserService.java", JAVA_SOURCE, {"UserService", "findAll"}),
    ("go", "service.go", GO_SOURCE, {"Service", "Run", "main"}),
    ("rust", "store.rs", RUST_SOURCE, {"Store", "new", "get"}),
    ("php", "app/Models/User.php", PHP_SOURCE, {"User", "posts"}),
]


@pytest.mark.parametrize("language,path,source,expected", CASES)
def test_parser_extracts_symbols(language, path, source, expected):
    parser = registry.parser_for_path(path)
    assert parser is not None, f"No parser for {path}"
    parsed = parser.parse(path, source)
    assert parsed.language == language
    assert parsed.parse_ok
    names = {symbol.name for symbol in parsed.symbols}
    assert expected <= names


def test_python_parser_extracts_imports_and_calls():
    parser = registry.parser_for_path("app/service.py")
    parsed = parser.parse("app/service.py", PYTHON_SOURCE)
    modules = {record.module for record in parsed.imports}
    assert "app.models" in modules
    assert "os" in modules
    call_names = {call.name for call in parsed.calls}
    assert {"print", "Greeter", "greet"} <= call_names


def test_typescript_parser_extracts_imports():
    parser = registry.parser_for_path("src/UserCard.tsx")
    parsed = parser.parse("src/UserCard.tsx", TYPESCRIPT_SOURCE)
    assert any(record.module == "./client" for record in parsed.imports)


def test_registry_validates_all_grammars():
    assert registry.validate_grammars() == []
