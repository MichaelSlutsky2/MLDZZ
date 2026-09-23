<?php

namespace Tests\Feature;

use App\Models\Master;
use App\Models\Payment;
use App\Models\Referral;
use App\Models\ReferralEarning;
use App\Services\Referral\ReferralService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class ReferralApiTest extends TestCase
{
    use RefreshDatabase;

    private function makeReferrer(string $code = 'MASHA10'): Master
    {
        return Master::factory()->create(['referral_code' => $code]);
    }

    /**
     * @return array{0: Master, 1: Referral}
     */
    private function makePendingReferral(Master $referrer): array
    {
        $referred = Master::factory()->create();
        $referral = Referral::factory()->create([
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $referred->id,
        ]);

        return [$referred, $referral];
    }

    public function test_ping_is_alive(): void
    {
        $this->getJson('/api/ping')->assertOk()->assertExactJson(['ok' => true]);
    }

    public function test_attach_creates_referral(): void
    {
        $referrer = $this->makeReferrer();
        $newcomer = Master::factory()->create();

        $this->withHeader('X-Master-Id', $newcomer->id)
            ->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertCreated()
            ->assertJsonPath('data.referrerMasterId', $referrer->id)
            ->assertJsonPath('data.referredMasterId', $newcomer->id)
            ->assertJsonPath('data.status', Referral::STATUS_PENDING);

        $this->assertDatabaseHas('referrals', [
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $newcomer->id,
        ]);
    }

    public function test_attach_is_idempotent(): void
    {
        $this->makeReferrer();
        $newcomer = Master::factory()->create();

        $first = $this->withHeader('X-Master-Id', $newcomer->id)
            ->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertCreated();

        $second = $this->withHeader('X-Master-Id', $newcomer->id)
            ->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertOk();

        $this->assertSame(
            $first->json('data.referralId'),
            $second->json('data.referralId')
        );
        $this->assertSame(1, Referral::where('referred_master_id', $newcomer->id)->count());
    }

    public function test_attach_rejects_self(): void
    {
        $referrer = $this->makeReferrer();

        $this->withHeader('X-Master-Id', $referrer->id)
            ->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertStatus(422);

        $this->assertDatabaseCount('referrals', 0);
    }

    public function test_attach_rejects_unknown_code(): void
    {
        $newcomer = Master::factory()->create();

        $this->withHeader('X-Master-Id', $newcomer->id)
            ->postJson('/api/referrals/attach', ['code' => 'NOPE'])
            ->assertStatus(422);

        $this->assertDatabaseCount('referrals', 0);
    }

    public function test_attach_validates_code(): void
    {
        $newcomer = Master::factory()->create();

        $this->withHeader('X-Master-Id', $newcomer->id)
            ->postJson('/api/referrals/attach', [])
            ->assertStatus(422)
            ->assertJsonStructure(['errors' => ['code']]);
    }

    public function test_attach_requires_master(): void
    {
        $this->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertStatus(401);
    }

    public function test_attach_with_unknown_master_returns_401(): void
    {
        $this->makeReferrer();

        $this->withHeader('X-Master-Id', 999999)
            ->postJson('/api/referrals/attach', ['code' => 'MASHA10'])
            ->assertStatus(401);
    }

    public function test_my_lists_referred_with_counted_and_amount(): void
    {
        $referrer = $this->makeReferrer();
        $ira = Master::factory()->create(['name' => 'Ира']);
        $olya = Master::factory()->create(['name' => 'Оля']);

        Referral::factory()->create([
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $ira->id,
        ]);
        Referral::factory()->create([
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $olya->id,
        ]);

        Payment::factory()->create([
            'master_id' => $ira->id,
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ]);

        $response = $this->withHeader('X-Master-Id', $referrer->id)
            ->getJson('/api/referrals/my')
            ->assertOk()
            ->assertJsonCount(2, 'data');

        $response->assertJsonFragment([
            'masterId' => $ira->id,
            'name' => 'Ира',
            'isCounted' => true,
            'accruedAmount' => 30000,
        ]);

        $response->assertJsonFragment([
            'masterId' => $olya->id,
            'name' => 'Оля',
            'isCounted' => false,
            'accruedAmount' => 0,
        ]);
    }

    public function test_my_is_empty_without_referrals(): void
    {
        $newcomer = Master::factory()->create();

        $this->withHeader('X-Master-Id', $newcomer->id)
            ->getJson('/api/referrals/my')
            ->assertOk()
            ->assertExactJson(['data' => []]);
    }

    public function test_earnings_summary(): void
    {
        $referrer = $this->makeReferrer();

        [$pendingReferred] = $this->makePendingReferral($referrer);
        Payment::factory()->create([
            'master_id' => $pendingReferred->id,
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ]);

        $paidReferred = Master::factory()->create();
        $paidReferral = Referral::factory()->rewarded()->create([
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $paidReferred->id,
        ]);
        ReferralEarning::factory()->paid()->create([
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $paidReferred->id,
            'referral_id' => $paidReferral->id,
            'payment_amount' => 5000,
            'amount' => 5000,
        ]);

        $this->withHeader('X-Master-Id', $referrer->id)
            ->getJson('/api/referrals/earnings')
            ->assertOk()
            ->assertExactJson([
                'data' => [
                    'accruedTotal' => 35000,
                    'pendingTotal' => 30000,
                    'paidTotal' => 5000,
                    'countedReferrals' => 2,
                ],
            ]);
    }

    public function test_earnings_are_zero_without_referrals(): void
    {
        $newcomer = Master::factory()->create();

        $this->withHeader('X-Master-Id', $newcomer->id)
            ->getJson('/api/referrals/earnings')
            ->assertOk()
            ->assertExactJson([
                'data' => [
                    'accruedTotal' => 0,
                    'pendingTotal' => 0,
                    'paidTotal' => 0,
                    'countedReferrals' => 0,
                ],
            ]);
    }

    public function test_first_monetary_payment_creates_earning_and_rewards_referral(): void
    {
        $referrer = $this->makeReferrer();
        [$referred, $referral] = $this->makePendingReferral($referrer);

        Payment::factory()->create([
            'master_id' => $referred->id,
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ]);

        $this->assertDatabaseHas('referral_earnings', [
            'referrer_master_id' => $referrer->id,
            'referred_master_id' => $referred->id,
            'referral_id' => $referral->id,
            'payment_amount' => 3000,
            'amount' => 30000,
            'percent' => 10,
            'status' => ReferralEarning::STATUS_PENDING,
        ]);

        $this->assertSame(Referral::STATUS_REWARDED, $referral->fresh()->status);
    }

    public function test_zero_card_payment_blocks_earning(): void
    {
        $referrer = $this->makeReferrer();
        [$referred, $referral] = $this->makePendingReferral($referrer);

        Payment::factory()->create([
            'master_id' => $referred->id,
            'amount' => 0,
            'type' => Payment::TYPE_CARD,
        ]);
        Payment::factory()->create([
            'master_id' => $referred->id,
            'amount' => 2000,
            'type' => Payment::TYPE_CARD,
        ]);

        $this->assertDatabaseCount('referral_earnings', 0);
        $this->assertSame(Referral::STATUS_PENDING, $referral->fresh()->status);
    }

    public function test_non_monetary_payments_do_not_count(): void
    {
        $referrer = $this->makeReferrer();
        [$referred, $referral] = $this->makePendingReferral($referrer);

        Payment::factory()->promo()->create(['master_id' => $referred->id]);
        Payment::factory()->trial()->create(['master_id' => $referred->id]);

        $this->assertDatabaseCount('referral_earnings', 0);
        $this->assertSame(Referral::STATUS_PENDING, $referral->fresh()->status);
    }

    public function test_second_payment_does_not_reward_twice(): void
    {
        $referrer = $this->makeReferrer();
        [$referred] = $this->makePendingReferral($referrer);

        Payment::factory()->create([
            'master_id' => $referred->id,
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ]);
        Payment::factory()->create([
            'master_id' => $referred->id,
            'amount' => 3000,
            'type' => Payment::TYPE_CARD,
        ]);

        $this->assertDatabaseCount('referral_earnings', 1);
    }

    public function test_reward_amount_is_amount_times_percent_without_division(): void
    {
        $service = app(ReferralService::class);

        config(['referral.percent' => 10]);
        $this->assertSame(30000, $service->rewardAmount(3000));

        config(['referral.percent' => 5]);
        $this->assertSame(10000, $service->rewardAmount(2000));
    }

    public function test_demo_seeder_fixture(): void
    {
        $this->seed();

        $masha = Master::where('referral_code', 'MASHA10')->firstOrFail();

        $this->withHeader('X-Master-Id', $masha->id)
            ->getJson('/api/referrals/my')
            ->assertOk()
            ->assertJsonCount(4, 'data')
            ->assertJsonFragment([
                'name' => 'Ира',
                'isCounted' => true,
                'accruedAmount' => 30000,
            ])
            ->assertJsonFragment([
                'name' => 'Даша',
                'isCounted' => false,
                'accruedAmount' => 0,
            ]);

        $this->withHeader('X-Master-Id', $masha->id)
            ->getJson('/api/referrals/earnings')
            ->assertExactJson([
                'data' => [
                    'accruedTotal' => 30000,
                    'pendingTotal' => 30000,
                    'paidTotal' => 0,
                    'countedReferrals' => 1,
                ],
            ]);

        $this->assertSame(1, ReferralEarning::count());
    }
}

// В принципе все, 15 минут закончились )))) 
