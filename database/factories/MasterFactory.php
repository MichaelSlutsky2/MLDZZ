<?php

namespace Database\Factories;

use App\Models\Master;
use Illuminate\Database\Eloquent\Factories\Factory;
use Illuminate\Support\Str;

class MasterFactory extends Factory
{
    protected $model = Master::class;

    public function definition(): array
    {
        return [
            'name' => fake()->name(),
            'referral_code' => Str::upper(fake()->unique()->bothify('????##')),
        ];
    }
}
