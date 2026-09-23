<?php

namespace Database\Factories;

use App\Models\Master;
use App\Models\Payment;
use Illuminate\Database\Eloquent\Factories\Factory;

class PaymentFactory extends Factory
{
    protected $model = Payment::class;

    public function definition(): array
    {
        return [
            'master_id' => Master::factory(),
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ];
    }

    public function promo(): static
    {
        return $this->state(fn () => ['amount' => 0, 'type' => Payment::TYPE_PROMO]);
    }

    public function trial(): static
    {
        return $this->state(fn () => ['amount' => 0, 'type' => Payment::TYPE_TRIAL]);
    }
}
