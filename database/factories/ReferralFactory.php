<?php

namespace Database\Factories;

use App\Models\Master;
use App\Models\Referral;
use Illuminate\Database\Eloquent\Factories\Factory;

class ReferralFactory extends Factory
{
    protected $model = Referral::class;

    public function definition(): array
    {
        return [
            'referrer_master_id' => Master::factory(),
            'referred_master_id' => Master::factory(),
            'program' => Referral::PROGRAM_MASTER_INVITE,
            'status' => Referral::STATUS_PENDING,
        ];
    }

    public function rewarded(): static
    {
        return $this->state(fn () => ['status' => Referral::STATUS_REWARDED]);
    }
}
