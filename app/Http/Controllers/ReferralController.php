<?php

namespace App\Http\Controllers;

use App\Http\Requests\AttachReferralRequest;
use App\Models\Master;
use App\Services\Referral\ReferralService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class ReferralController extends Controller
{
    public function __construct(private ReferralService $referrals)
    {
    }

    public function attach(AttachReferralRequest $request): JsonResponse
    {
        $master = $this->master($request);
        $referral = $this->referrals->registerReferral($master, $request->string('code')->toString());

        if ($referral === null) {
            return response()->json([
                'message' => 'Код не найден или совпадает с вашим собственным',
            ], 422);
        }

        return response()->json([
            'data' => [
                'referralId' => $referral->id,
                'referrerMasterId' => $referral->referrer_master_id,
                'referredMasterId' => $referral->referred_master_id,
                'status' => $referral->status,
                'attachedAt' => $referral->created_at?->toIso8601String(),
            ],
        ], $referral->wasRecentlyCreated ? 201 : 200);
    }

    public function my(Request $request): JsonResponse
    {
        return response()->json([
            'data' => $this->referrals->referredMasters($this->master($request)),
        ]);
    }

    public function earnings(Request $request): JsonResponse
    {
        return response()->json([
            'data' => $this->referrals->earningsSummary($this->master($request)),
        ]);
    }

    private function master(Request $request): Master
    {
        return $request->attributes->get('current_master');
    }
}
