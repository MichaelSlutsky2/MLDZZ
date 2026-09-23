<?php

namespace Database\Factories;

use App\Models\Master;
use App\Models\Payment;
use App\Models\Referral;
use App\Models\ReferralEarning;
use Illuminate\Database\Eloquent\Factories\Factory;

class ReferralEarningFactory extends Factory
{
    protected $model = ReferralEarning::class;

    public function definition(): array
    {
        return [
            'referrer_master_id' => Master::factory(),
            'referred_master_id' => Master::factory(),
            'referral_id' => Referral::factory(),
            'payment_id' => Payment::factory()->promo(),
            'payment_amount' => 3000,
            'amount' => 30000,
            'percent' => 10,
            'status' => ReferralEarning::STATUS_PENDING,
        ];
    }

    public function paid(): static
    {
        return $this->state(fn () => ['status' => ReferralEarning::STATUS_PAID]);
    }
}
